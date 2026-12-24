import hashlib
import re

ENTITY_LABELS = {"Condition", "RiskFactor", "Test", "Intervention"}
RELATION_TYPES = {
    "INCREASES_RISK_OF",
    "DIAGNOSES",
    "REDUCES_RISK_OF",
    "ADDRESSES",
    "SHOULD_TEST_WITH",
    "INCLUDES",
}
# Published risk reduction carried by a REDUCES_RISK_OF relation: `percent` (up to `percent_max`
# when the source gives a range) for each `per`, measured by `study`, quoted in `evidence_id`.
EFFECT_FIELDS = ("percent", "percent_max", "per", "study", "evidence_id")
PREVENTED = "type2_diabetes"  # the condition whose risk the advice tries to lower
# Languages of the corpus. Each needs its own cleaning rules in scripts/collect_corpus.py.
SOURCE_LANGUAGES = {"vi", "en"}


class KnowledgeBaseError(ValueError):
    pass


def reports_percent(text, percent):
    """True when a passage states the reduction itself, or the hazard ratio it comes from."""
    ratio = f"0[.·]{100 - percent:02d}"
    stated = rf"(?<![\d.·]){percent}(?:[–-]\d+)?\s?(?:%|percent)"
    return bool(re.search(rf"{stated}|{ratio}(?!\d)", text))


def _effect_errors(rel, texts):
    effect = rel.get("effect")
    if effect is None:
        return []
    if rel["type"] != "REDUCES_RISK_OF":
        return ["only REDUCES_RISK_OF can carry an effect"]
    if effect.get("evidence_id") not in rel.get("evidence", []):
        return ["effect is not backed by the evidence of the relation"]
    text = texts.get(effect["evidence_id"], "")
    numbers = [effect.get("percent"), effect.get("percent_max")]
    return [
        f"{number}% is not in {effect['evidence_id']}"
        for number in numbers
        if number is not None and not reports_percent(text, number)
    ]


def validate_kb(kb):
    """Validate collected or queried knowledge. Returns the KB; raises KnowledgeBaseError."""
    errors = []

    def ids_of(items, kind):
        ids = [item.get("id") for item in items]
        if len(ids) != len(set(ids)):
            errors.append(f"duplicate {kind} ids")
        return set(ids)

    source_ids = ids_of(kb.get("sources", []), "source")
    entity_ids = ids_of(kb.get("entities", []), "entity")
    evidence_ids = ids_of(kb.get("evidence", []), "evidence")

    for source in kb.get("sources", []):
        # `lang` is optional so a KB exported before it existed still validates.
        if source.get("lang") is not None and source["lang"] not in SOURCE_LANGUAGES:
            errors.append(f"source {source.get('id')}: unsupported lang {source['lang']}")
    for entity in kb.get("entities", []):
        if entity.get("label") not in ENTITY_LABELS:
            errors.append(f"entity {entity.get('id')}: unknown label {entity.get('label')}")
        aliases = entity.get("aliases")
        if aliases is not None and (
            not isinstance(aliases, list)
            or not all(isinstance(a, str) and a.strip() for a in aliases)
        ):
            errors.append(f"entity {entity.get('id')}: aliases must be a list of non-empty strings")
    for item in kb.get("evidence", []):
        if item.get("source") not in source_ids:
            errors.append(f"evidence {item['id']}: unknown source {item.get('source')}")
        if not item.get("text"):
            errors.append(f"evidence {item['id']}: empty text")
    texts = {item["id"]: item.get("text") or "" for item in kb.get("evidence", [])}
    for rel in kb.get("relations", []):
        name = f"{rel.get('from')}-{rel.get('type')}->{rel.get('to')}"
        if rel.get("type") not in RELATION_TYPES:
            errors.append(f"relation {name}: unknown type")
        for end in ("from", "to"):
            if rel.get(end) not in entity_ids:
                errors.append(f"relation {name}: unknown entity {rel.get(end)}")
        if not rel.get("evidence"):
            errors.append(f"relation {name}: no evidence")
        for evidence_id in rel.get("evidence", []):
            if evidence_id not in evidence_ids:
                errors.append(f"relation {name}: unknown evidence {evidence_id}")
        errors += [f"relation {name}: {error}" for error in _effect_errors(rel, texts)]

    if errors:
        raise KnowledgeBaseError("; ".join(errors))
    return kb


def evidence_id(source_id, text):
    """Stable evidence id from the passage content, so ids survive re-chunking of other passages.

    Whitespace is normalised so the id matches whether the text came from the collector or
    back from Neo4j / the Cypher script (which collapse newlines).
    """
    digest = hashlib.sha256(" ".join(text.split()).encode("utf-8")).hexdigest()[:8]
    return f"ev-{source_id}-{digest}"


def relation_name(rel):
    return f"{rel['from']}-{rel['type']}->{rel['to']}"


def rebase_relations(relations, evidence_ids):
    """Point curated relations at a freshly collected evidence set.

    Returns (kept, dropped, unsupported): relations with only the evidence ids that still
    exist, {relation name: [missing ids]}, and the relations left with no evidence at all
    (these are not in `kept`). A published effect goes with the passage that states it.
    """
    kept, dropped, unsupported = [], {}, []
    for rel in relations:
        present = [i for i in rel["evidence"] if i in evidence_ids]
        missing = [i for i in rel["evidence"] if i not in evidence_ids]
        if missing:
            dropped[relation_name(rel)] = missing
        if present:
            kept.append({**rel, "evidence": present})
            if rel.get("effect") and rel["effect"]["evidence_id"] in missing:
                kept[-1]["effect"] = None
        else:
            unsupported.append(rel)
    return kept, dropped, unsupported


def _cy(value):
    """Cypher literal for a str / int / None / list of str."""
    if value is None:
        return "null"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, list):
        return "[" + ", ".join(_cy(item) for item in value) + "]"
    text = " ".join(str(value).splitlines())
    text = text.replace("\\", "\\\\").replace("'", "\\'")
    return f"'{text}'"


def to_cypher(kb):
    """The whole KB as one idempotent Cypher script (same graph as KnowledgeGraph.load).

    Run it with `cypher-shell -f kb_diabet.cypher` or paste it into Neo4j Browser.
    """
    validate_kb(kb)
    version = _cy(kb["version"])
    out = [
        f"// Diabetes knowledge graph - KB version {kb['version']}",
        f"// {len(kb['sources'])} sources, {len(kb['entities'])} entities, "
        f"{len(kb['evidence'])} evidence passages, {len(kb['relations'])} relations",
        "// Generated by scripts/export_kb_cypher.py from Neo4j; do not edit by hand.",
        "",
        "// --- Constraints ---",
    ]
    for label in ("Entity", "Evidence", "Source"):
        out.append(
            f"CREATE CONSTRAINT {label.lower()}_id IF NOT EXISTS FOR (n:{label}) REQUIRE n.id IS UNIQUE;"
        )

    out += ["", "// --- Sources ---"]
    for item in kb["sources"]:
        out.append(
            f"MERGE (s:Source {{id: {_cy(item['id'])}}}) SET s.title = {_cy(item.get('title'))}, "
            f"s.publisher = {_cy(item.get('publisher'))}, s.year = {_cy(item.get('year'))}, "
            f"s.url = {_cy(item.get('url'))}, s.lang = {_cy(item.get('lang'))}, "
            f"s.kb_version = {version};"
        )

    out += ["", "// --- Entities (conditions, risk factors, tests, interventions) ---"]
    for item in kb["entities"]:
        key = f", n.key = {_cy(item['key'])}" if item.get("key") else ""
        if item.get("aliases"):
            key += f", n.aliases = {_cy(item['aliases'])}"
        if item.get("action"):
            key += f", n.action = {_cy(item['action'])}"
        out.append(
            f"MERGE (n:Entity {{id: {_cy(item['id'])}}}) SET n:{item['label']}, "
            f"n.name = {_cy(item['name'])}, n.description = {_cy(item.get('description'))}{key}, "
            f"n.kb_version = {version};"
        )

    out += ["", "// --- Evidence passages, each linked to its source ---"]
    for item in kb["evidence"]:
        # Machine translation of a foreign passage, used only to search (tools/translation.py).
        translation = ""
        if item.get("text_vi"):
            translation = (
                f"e.section_vi = {_cy(item['section_vi'])}, e.text_vi = {_cy(item['text_vi'])}, "
            )
        out.append(
            f"MERGE (e:Evidence {{id: {_cy(item['id'])}}}) SET e.text = {_cy(item['text'])}, "
            f"e.section = {_cy(item.get('section'))}, {translation}e.kb_version = {version} "
            f"WITH e MATCH (s:Source {{id: {_cy(item['source'])}}}) "
            f"MERGE (e)-[f:FROM]->(s) SET f.kb_version = {version};"
        )

    out += ["", "// --- Relations between entities (each carries its evidence ids) ---"]
    for rel in kb["relations"]:
        effect = "".join(
            f"r.effect_{field} = {_cy(rel['effect'].get(field))}, "
            for field in (EFFECT_FIELDS if rel.get("effect") else ())
        )
        out.append(
            f"MATCH (a:Entity {{id: {_cy(rel['from'])}}}), (b:Entity {{id: {_cy(rel['to'])}}}) "
            f"MERGE (a)-[r:{rel['type']}]->(b) "
            f"SET r.evidence_ids = {_cy(rel['evidence'])}, {effect}r.kb_version = {version};"
        )

    out += [
        "",
        "// --- Remove items left over from older KB versions ---",
        f"MATCH ()-[r]->() WHERE r.kb_version <> {version} DELETE r;",
        f"MATCH (n) WHERE (n:Entity OR n:Evidence OR n:Source) AND n.kb_version <> {version} DETACH DELETE n;",
        "",
    ]
    return "\n".join(out)


_EFFECT_MAP = "{" + ", ".join(f"{field}: r.effect_{field}" for field in EFFECT_FIELDS) + "}"


def create_driver(settings):
    from neo4j import GraphDatabase

    auth = (settings.neo4j_user, settings.neo4j_password) if settings.neo4j_password else None
    return GraphDatabase.driver(settings.neo4j_uri, auth=auth)


class KnowledgeGraph:
    """Diabetes knowledge graph stored in Neo4j. Takes a driver so tests can pass a fake."""

    def __init__(self, driver, database="neo4j"):
        self.driver = driver
        self.database = database

    def _run(self, query, **params):
        with self.driver.session(database=self.database) as session:
            return [record.data() for record in session.run(query, **params)]

    def ping(self):
        self._run("RETURN 1 AS ok")

    def ensure_schema(self):
        for label in ("Entity", "Evidence", "Source"):
            self._run(
                f"CREATE CONSTRAINT {label.lower()}_id IF NOT EXISTS "
                f"FOR (n:{label}) REQUIRE n.id IS UNIQUE"
            )

    def load(self, kb):
        """Idempotent upsert of collected knowledge; items that are not in `kb` are removed."""
        validate_kb(kb)
        self.ensure_schema()
        version = kb["version"]

        self._run(
            "UNWIND $rows AS row MERGE (s:Source {id: row.id}) "
            "SET s.title = row.title, s.publisher = row.publisher, s.year = row.year, "
            "s.url = row.url, s.lang = row.lang, s.kb_version = $version",
            rows=kb["sources"],
            version=version,
        )
        for label in sorted({e["label"] for e in kb["entities"]}):
            rows = [e for e in kb["entities"] if e["label"] == label]
            self._run(
                "UNWIND $rows AS row MERGE (n:Entity {id: row.id}) "
                f"SET n:{label}, n.name = row.name, n.description = row.description, "
                "n.key = row.key, n.aliases = row.aliases, n.action = row.action, "
                "n.kb_version = $version",
                rows=rows,
                version=version,
            )
        self._run(
            "UNWIND $rows AS row MERGE (e:Evidence {id: row.id}) "
            "SET e.text = row.text, e.section = row.section, e.section_vi = row.section_vi, "
            "e.text_vi = row.text_vi, e.kb_version = $version "
            "WITH e, row MATCH (s:Source {id: row.source}) MERGE (e)-[f:FROM]->(s) SET f.kb_version = $version",
            rows=kb["evidence"],
            version=version,
        )
        for rel_type in sorted({r["type"] for r in kb["relations"]}):
            rows = [r for r in kb["relations"] if r["type"] == rel_type]
            self._run(
                "UNWIND $rows AS row "
                "MATCH (a:Entity {id: row.from}), (b:Entity {id: row.to}) "
                f"MERGE (a)-[r:{rel_type}]->(b) "
                "SET r.evidence_ids = row.evidence, "
                + "".join(f"r.effect_{field} = row.effect.{field}, " for field in EFFECT_FIELDS)
                + "r.kb_version = $version",
                rows=rows,
                version=version,
            )

        self.prune(kb)

    def prune(self, kb):
        """Delete by id: versions are dates, so a second load on the same day keeps its version."""
        self._run(
            "MATCH (a:Entity)-[r]->(b:Entity) WHERE NOT [a.id, type(r), b.id] IN $keep DELETE r",
            keep=[[r["from"], r["type"], r["to"]] for r in kb["relations"]],
        )
        self._run(
            "MATCH (n) WHERE (n:Entity OR n:Evidence OR n:Source) AND NOT n.id IN $keep "
            "DETACH DELETE n",
            keep=[item["id"] for k in ("sources", "entities", "evidence") for item in kb[k]],
        )

    def stats(self):
        return self._run(
            "MATCH (n) WHERE n:Entity OR n:Evidence OR n:Source "
            "WITH count(n) AS nodes "
            "OPTIONAL MATCH ()-[r]->() "
            "RETURN nodes, count(r) AS relationships"
        )[0]

    def all_evidence(self):
        """Every evidence passage with its source, the corpus the RetrievalAgent embeds."""
        return self._run(
            "MATCH (e:Evidence)-[:FROM]->(s:Source) "
            "RETURN e.id AS evidence_id, e.text AS text, e.section AS section, "
            "e.text_vi AS text_vi, e.section_vi AS section_vi, "
            "s.id AS source_id, s.title AS source_title, s.publisher AS publisher, "
            "s.year AS year, s.url AS url, s.lang AS lang ORDER BY evidence_id"
        )

    def export_kb(self):
        """Read the current KB in one query for evaluation, reports and Cypher export."""
        row = self._run(
            "CALL () { MATCH (s:Source) WITH s ORDER BY s.id "
            "RETURN collect(s { .id, .title, .publisher, .year, .url, .lang }) AS sources, "
            "collect(DISTINCT s.kb_version) AS versions } "
            "CALL () { MATCH (n:Entity) WITH n ORDER BY n.id "
            "RETURN collect(n { .id, .name, .description, .key, .aliases, .action, "
            "label: [l IN labels(n) WHERE l IN $labels][0] }) AS entities } "
            "CALL () { MATCH (e:Evidence)-[:FROM]->(s:Source) WITH e, s ORDER BY e.id "
            "RETURN collect(e { .id, .text, .section, .text_vi, .section_vi, source: s.id }) AS evidence } "
            "CALL () { MATCH (a:Entity)-[r]->(b:Entity) WHERE type(r) IN $relation_types "
            "WITH a, r, b ORDER BY a.id, type(r), b.id "
            "RETURN collect({`from`: a.id, `to`: b.id, type: type(r), "
            "evidence: r.evidence_ids, effect: "
            f"CASE WHEN r.effect_percent IS NULL THEN null ELSE {_EFFECT_MAP} END}}) AS relations }} "
            "RETURN sources, entities, evidence, relations, versions",
            labels=sorted(ENTITY_LABELS),
            relation_types=sorted(RELATION_TYPES),
        )[0]
        versions = row.pop("versions")
        if not row["sources"] or not row["evidence"] or len(versions) != 1:
            raise KnowledgeBaseError(
                "Neo4j KB is empty or has inconsistent versions; "
                "load artifacts/kb_diabet.cypher or run scripts/collect_corpus.py."
            )
        row["version"] = versions[0]
        return validate_kb(row)

    def kb_version(self):
        rows = self._run("MATCH (s:Source) RETURN s.kb_version AS version LIMIT 1")
        return rows[0]["version"] if rows else None

    def relations_with_evidence(self, entity_id, limit=20):
        """Every relation touching the entity, each with its supporting evidence and source."""
        return self._run(
            "MATCH (a:Entity {id: $id})-[r]-(b:Entity) "
            "WITH a, r, b, startNode(r) = a AS outgoing "
            "UNWIND r.evidence_ids AS evidence_id "
            "MATCH (e:Evidence {id: evidence_id})-[:FROM]->(s:Source) "
            "RETURN type(r) AS relation, outgoing, b.id AS other_id, b.name AS other_name, "
            "e.id AS evidence_id, e.text AS evidence, e.section AS section, "
            "s.id AS source_id, s.title AS source_title, s.publisher AS publisher, "
            "s.year AS year, s.url AS url, s.lang AS lang "
            "ORDER BY relation, other_name, evidence_id LIMIT $limit",
            id=entity_id,
            limit=limit,
        )

    def graph(self):
        """Whole graph for display: entities, relations (with evidence counts) and corpus sizes."""
        entities = self._run(
            "MATCH (n:Entity) RETURN n.id AS id, n.name AS name, n.description AS description, "
            "n.key AS key, [l IN labels(n) WHERE l <> 'Entity'][0] AS label ORDER BY label, name"
        )
        relations = self._run(
            "MATCH (a:Entity)-[r]->(b:Entity) RETURN a.id AS `from`, type(r) AS type, "
            "b.id AS `to`, size(r.evidence_ids) AS evidence_count ORDER BY `from`, type, `to`"
        )
        counts = self._run(
            "OPTIONAL MATCH (e:Evidence) WITH count(e) AS evidence "
            "OPTIONAL MATCH (s:Source) RETURN evidence, count(s) AS sources"
        )[0]
        return {
            "version": self.kb_version(),
            "entities": entities,
            "relations": relations,
            "evidence_count": counts["evidence"],
            "source_count": counts["sources"],
        }

    def risk_factor_terms(self):
        """Every risk factor with the words people use for it (name + `aliases`), keyed by id.

        Synonyms are KB data, not code, so they are versioned and reviewed with the knowledge.
        Factors without a model `key` are included too.
        """
        rows = self._run(
            "MATCH (f:RiskFactor) RETURN f.id AS id, f.key AS key, f.name AS name, "
            "coalesce(f.aliases, []) AS aliases ORDER BY id"
        )
        return {row["id"]: row for row in rows}

    def interventions(self):
        """Every intervention: the action to take, the model features it improves, the smaller
        interventions it includes, and the published effect on `PREVENTED` (None if unmeasured)."""
        return self._run(
            "MATCH (i:Intervention) "
            "OPTIONAL MATCH (i)-[r:REDUCES_RISK_OF]->(:Entity {id: $prevented}) "
            "WHERE r.effect_percent IS NOT NULL "
            f"RETURN i.id AS id, i.action AS action, CASE WHEN r IS NULL THEN null ELSE {_EFFECT_MAP} "
            "END AS effect, [(i)-[:ADDRESSES]->(f:RiskFactor) WHERE f.key IS NOT NULL | f.key] "
            "AS factors, [(i)-[:INCLUDES]->(part:Intervention) | part.id] AS includes ORDER BY id",
            prevented=PREVENTED,
        )

    def _support(self, match, values, limit):
        return self._run(
            f"MATCH (f:RiskFactor) WHERE {match} "
            "MATCH (x:Entity)-[r]-(f) WHERE (x:Intervention OR x:Test) "
            "AND type(r) IN ['ADDRESSES', 'SHOULD_TEST_WITH'] "
            "UNWIND r.evidence_ids AS evidence_id "
            "MATCH (e:Evidence {id: evidence_id})-[:FROM]->(s:Source) "
            "RETURN f.key AS factor_key, x.name AS support_name, e.id AS evidence_id, s.url AS url "
            "ORDER BY f.id, support_name LIMIT $limit",
            values=list(values),
            limit=limit,
        )

    def support_for_risk_factors(self, factor_keys, limit=20):
        """Interventions and tests linked to risk factors (by model feature key), with evidence."""
        return self._support("f.key IN $values", factor_keys, limit)

    def support_for_factor_ids(self, factor_ids, limit=50):
        """Same as `support_for_risk_factors`, by entity id (covers factors without a key)."""
        return self._support("f.id IN $values", factor_ids, limit)

    def risk_evidence_for_factors(self, factor_ids, limit=50):
        """Conditions each risk factor (by entity id) raises the risk of, with the evidence."""
        return self._run(
            "MATCH (f:RiskFactor) WHERE f.id IN $ids "
            "MATCH (f)-[r:INCREASES_RISK_OF]->(c:Entity) "
            "UNWIND r.evidence_ids AS evidence_id "
            "MATCH (e:Evidence {id: evidence_id}) "
            "RETURN f.name AS factor_name, c.name AS condition_name, e.id AS evidence_id "
            "ORDER BY f.id, c.id, evidence_id LIMIT $limit",
            ids=list(factor_ids),
            limit=limit,
        )
