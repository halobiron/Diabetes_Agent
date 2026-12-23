import hashlib

ENTITY_LABELS = {"Condition", "RiskFactor", "Test", "Intervention"}
RELATION_TYPES = {
    "INCREASES_RISK_OF",
    "DIAGNOSES",
    "REDUCES_RISK_OF",
    "ADDRESSES",
    "SHOULD_TEST_WITH",
}
# Languages of the corpus. Each needs its own cleaning rules in scripts/collect_corpus.py.
SOURCE_LANGUAGES = {"vi", "en"}


class KnowledgeBaseError(ValueError):
    pass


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
    (these are not in `kept`).
    """
    kept, dropped, unsupported = [], {}, []
    for rel in relations:
        present = [i for i in rel["evidence"] if i in evidence_ids]
        missing = [i for i in rel["evidence"] if i not in evidence_ids]
        if missing:
            dropped[relation_name(rel)] = missing
        if present:
            kept.append({**rel, "evidence": present})
        else:
            unsupported.append(rel)
    return kept, dropped, unsupported


def _cy(value):
    """Cypher literal for a str / int / None / list of str."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, (list, tuple)):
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
        out.append(
            f"MERGE (n:Entity {{id: {_cy(item['id'])}}}) SET n:{item['label']}, "
            f"n.name = {_cy(item['name'])}, n.description = {_cy(item.get('description'))}{key}, "
            f"n.kb_version = {version};"
        )

    out += ["", "// --- Evidence passages, each linked to its source ---"]
    for item in kb["evidence"]:
        out.append(
            f"MERGE (e:Evidence {{id: {_cy(item['id'])}}}) SET e.text = {_cy(item['text'])}, "
            f"e.section = {_cy(item.get('section'))}, e.kb_version = {version} "
            f"WITH e MATCH (s:Source {{id: {_cy(item['source'])}}}) "
            f"MERGE (e)-[f:FROM]->(s) SET f.kb_version = {version};"
        )

    out += ["", "// --- Relations between entities (each carries its evidence ids) ---"]
    for rel in kb["relations"]:
        out.append(
            f"MATCH (a:Entity {{id: {_cy(rel['from'])}}}), (b:Entity {{id: {_cy(rel['to'])}}}) "
            f"MERGE (a)-[r:{rel['type']}]->(b) "
            f"SET r.evidence_ids = {_cy(rel['evidence'])}, r.kb_version = {version};"
        )

    out += [
        "",
        "// --- Remove items left over from older KB versions ---",
        f"MATCH ()-[r]->() WHERE r.kb_version <> {version} DELETE r;",
        f"MATCH (n) WHERE (n:Entity OR n:Evidence OR n:Source) AND n.kb_version <> {version} DETACH DELETE n;",
        "",
    ]
    return "\n".join(out)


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

    def load(self, kb, prune=True):
        """Idempotent upsert of collected knowledge; prune removes items from older versions."""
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
                "n.key = row.key, n.aliases = row.aliases, n.kb_version = $version",
                rows=rows,
                version=version,
            )
        self._run(
            "UNWIND $rows AS row MERGE (e:Evidence {id: row.id}) "
            "SET e.text = row.text, e.section = row.section, e.kb_version = $version "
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
                "SET r.evidence_ids = row.evidence, r.kb_version = $version",
                rows=rows,
                version=version,
            )

        if prune:
            self.prune(version)

    def prune(self, version):
        self._run("MATCH ()-[r]->() WHERE r.kb_version <> $v DELETE r", v=version)
        self._run(
            "MATCH (n) WHERE (n:Entity OR n:Evidence OR n:Source) AND n.kb_version <> $v "
            "DETACH DELETE n",
            v=version,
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
            "RETURN collect(n { .id, .name, .description, .key, .aliases, "
            "label: [l IN labels(n) WHERE l IN $labels][0] }) AS entities } "
            "CALL () { MATCH (e:Evidence)-[:FROM]->(s:Source) WITH e, s ORDER BY e.id "
            "RETURN collect(e { .id, .text, .section, source: s.id }) AS evidence } "
            "CALL () { MATCH (a:Entity)-[r]->(b:Entity) WHERE type(r) IN $relation_types "
            "WITH a, r, b ORDER BY a.id, type(r), b.id "
            "RETURN collect({`from`: a.id, `to`: b.id, type: type(r), "
            "evidence: r.evidence_ids}) AS relations } "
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

    def risk_factor_names(self):
        """Risk-factor key -> display name, e.g. {"BMI": "Overweight or obesity"}."""
        rows = self._run(
            "MATCH (f:RiskFactor) WHERE f.key IS NOT NULL RETURN f.key AS key, f.name AS name"
        )
        return {row["key"]: row["name"] for row in rows}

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
        Factors without a model `key` (e.g. family history) are included too.
        """
        rows = self._run(
            "MATCH (f:RiskFactor) RETURN f.id AS id, f.key AS key, f.name AS name, "
            "coalesce(f.aliases, []) AS aliases ORDER BY id"
        )
        return {row["id"]: row for row in rows}

    def _support(self, match, values, limit):
        return self._run(
            f"MATCH (f:RiskFactor) WHERE {match} "
            "MATCH (x:Entity)-[r]-(f) WHERE (x:Intervention OR x:Test) "
            "AND type(r) IN ['ADDRESSES', 'SHOULD_TEST_WITH'] "
            "UNWIND r.evidence_ids AS evidence_id "
            "MATCH (e:Evidence {id: evidence_id})-[:FROM]->(s:Source) "
            "RETURN f.id AS risk_factor, f.key AS factor_key, x.id AS support_id, x.name AS support_name, "
            "labels(x) AS support_labels, type(r) AS relation, e.id AS evidence_id, "
            "e.text AS evidence, s.id AS source_id, s.title AS source_title, s.url AS url, "
            "s.lang AS lang "
            "ORDER BY risk_factor, support_name LIMIT $limit",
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
            "RETURN f.id AS factor_id, f.name AS factor_name, c.id AS condition_id, "
            "c.name AS condition_name, e.id AS evidence_id "
            "ORDER BY factor_id, condition_id, evidence_id LIMIT $limit",
            ids=list(factor_ids),
            limit=limit,
        )
