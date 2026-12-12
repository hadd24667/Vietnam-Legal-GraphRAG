import { ArrowUpRight, BookOpenText } from "lucide-react";
import type { Citation } from "@/types/chat";

interface CitationPanelProps {
  citationId?: string;
  citation?: Citation;
}

export function CitationPanel({ citationId, citation }: CitationPanelProps) {
  if (!citationId) {
    return (
      <div className="evidence-empty">
        <BookOpenText aria-hidden="true" />
        <h3>Đối chiếu với điều luật</h3>
        <p>Chọn một số trích dẫn như <span className="example-marker">[1]</span> trong câu trả lời để đọc đoạn luật tương ứng.</p>
      </div>
    );
  }

  const passage = citation?.passage ?? citation?.preview;
  const locations = [
    { label: "Điều", value: citation?.article },
    { label: "Khoản", value: citation?.clause },
    { label: "Điểm", value: citation?.point },
  ].filter(({ value }) => value);

  return (
    <div className="evidence-detail">
      <h3><span className="evidence-number">[{citationId}]</span>{citation?.label ?? citation?.sourceLabel ?? "Trích dẫn"}</h3>

      {citation?.sourceLabel && citation.sourceLabel !== citation.label && citation.label && (
        <p className="evidence-source">{citation.sourceLabel}</p>
      )}
      {locations.length > 0 && (
        <dl className="legal-location">
          {locations.map(({ label, value }) => (
            <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
          ))}
        </dl>
      )}

      {passage ? (
        <figure className="passage">
          <figcaption>{citation?.passage ? "Đoạn trích" : "Đoạn trích rút gọn"}</figcaption>
          <blockquote>{passage}</blockquote>
        </figure>
      ) : (
        <p className="evidence-missing">
          {citation
            ? "Trích dẫn này chưa có văn bản để đối chiếu."
            : "Không tìm thấy đoạn luật tương ứng với số trích dẫn này trong câu trả lời."}
        </p>
      )}

      {citation?.sourceUrl && (
        <a className="button button-quiet source-link" href={citation.sourceUrl} target="_blank" rel="noopener noreferrer">
          Mở văn bản nguồn <ArrowUpRight aria-hidden="true" />
        </a>
      )}
    </div>
  );
}
