import { ExternalLink } from "lucide-react";

import type { Citation } from "@/types/healthcare";

// The interface and answers are Vietnamese; mark passages quoted from sources in another language.
const ANSWER_LANGUAGE = "vi";
const LANGUAGE_NAMES: Record<string, string> = { en: "tiếng Anh" };

export function sourceLanguage(lang?: string | null) {
  if (!lang || lang === ANSWER_LANGUAGE) return null;
  return { code: lang.toUpperCase(), name: LANGUAGE_NAMES[lang] ?? lang };
}

export function CitationLink({ citation }: { citation: Citation }) {
  const line = [citation.source_title, citation.publisher, citation.year].filter(Boolean).join(", ");
  const language = sourceLanguage(citation.lang);
  const badge = language ? (
    <>
      <span aria-hidden="true" className="ml-1.5 rounded border border-border px-1 text-[10px] font-medium uppercase leading-4 text-muted no-underline">{language.code}</span>
      <span className="sr-only"> (nguồn {language.name})</span>
    </>
  ) : null;
  return citation.url ? (
    <a href={citation.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-info underline-offset-2 hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-info">
      {line}<ExternalLink aria-hidden="true" className="h-3 w-3" />{badge}<span className="sr-only"> (mở trang nguồn)</span>
    </a>
  ) : (
    <span>{line}{badge}</span>
  );
}
