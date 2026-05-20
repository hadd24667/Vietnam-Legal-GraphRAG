/**
 * Answer display panel component.
 */

"use client";

import type { ReactNode } from "react";

interface AnswerPanelProps {
  answer: string;
  isLoading: boolean;
}

type MarkdownBlock =
  | { type: "heading"; text: string; level: number; section: string }
  | { type: "paragraph"; text: string; section: string }
  | { type: "list"; items: string[]; section: string };

function sectionKey(text: string) {
  return text
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");
}

function parseMarkdown(markdown: string): MarkdownBlock[] {
  const lines = markdown.replace(/\r\n/g, "\n").split("\n");
  const blocks: MarkdownBlock[] = [];
  let paragraph: string[] = [];
  let listItems: string[] = [];
  let currentSection = "";

  const flushParagraph = () => {
    if (paragraph.length > 0) {
      blocks.push({
        type: "paragraph",
        text: paragraph.join("\n").trim(),
        section: currentSection,
      });
      paragraph = [];
    }
  };

  const flushList = () => {
    if (listItems.length > 0) {
      blocks.push({ type: "list", items: listItems, section: currentSection });
      listItems = [];
    }
  };

  for (const rawLine of lines) {
    const line = rawLine.trimEnd();
    const heading = line.match(/^(#{1,3})\s+(.+)$/);
    const bullet = line.match(/^[-*]\s+(.+)$/);

    if (!line.trim()) {
      flushParagraph();
      flushList();
      continue;
    }

    if (heading) {
      flushParagraph();
      flushList();
      currentSection = sectionKey(heading[2]);
      blocks.push({
        type: "heading",
        text: heading[2],
        level: heading[1].length,
        section: currentSection,
      });
      continue;
    }

    if (bullet) {
      flushParagraph();
      listItems.push(bullet[1]);
      continue;
    }

    flushList();
    paragraph.push(line);
  }

  flushParagraph();
  flushList();
  return blocks;
}

function renderInline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*|\[\d+\])/g).map((part, index) => {
    if (/^\[\d+\]$/.test(part)) {
      return (
        <span
          key={index}
          className="mx-0.5 inline-flex translate-y-[-1px] rounded-full bg-[#DCEEFF] px-2 py-0.5 text-[0.78rem] font-bold text-[#1E6FB8]"
        >
          {part}
        </span>
      );
    }

    if (/^\*\*[^*]+\*\*$/.test(part)) {
      return (
        <strong key={index} className="font-semibold text-[#12324D]">
          {part.slice(2, -2)}
        </strong>
      );
    }

    return part.split("\n").map((line, lineIndex) => (
      <span key={`${index}-${lineIndex}`}>
        {lineIndex > 0 && <br />}
        {line}
      </span>
    ));
  });
}

function isWarningSection(section: string) {
  return section.includes("luu y") || section.includes("canh bao");
}

export function AnswerPanel({ answer, isLoading }: AnswerPanelProps) {
  if (isLoading) {
    return (
      <div className="w-full rounded-2xl border border-[#CFE0F2] bg-white/95 p-7 shadow-[0_16px_45px_rgba(42,93,143,0.08)]">
        <div className="flex items-center justify-center gap-3">
          <div className="h-2.5 w-2.5 animate-pulse rounded-full bg-[#2F80D1]" />
          <p className="text-base leading-7 text-[#5B6472]">
            Đang truy xuất căn cứ pháp lý và sinh câu trả lời...
          </p>
        </div>
      </div>
    );
  }

  if (!answer) {
    return (
      <div className="w-full rounded-2xl border border-dashed border-[#CFE0F2] bg-white/90 p-10 text-center shadow-sm">
        <div className="mb-3 text-4xl text-[#9FC9EE]">§</div>
        <p className="text-base leading-7 text-[#5B6472]">
          Nhập câu hỏi pháp luật để bắt đầu tra cứu bằng GraphRAG.
        </p>
      </div>
    );
  }

  const blocks = parseMarkdown(answer);

  return (
    <section className="w-full rounded-2xl border border-[#CFE0F2] bg-white p-6 shadow-[0_18px_50px_rgba(42,93,143,0.10)] sm:p-8">
      <div className="mb-6 border-b border-[#E0EBF6] pb-4">
        <p className="text-sm font-semibold uppercase tracking-[0.08em] text-[#2F80D1]">
          Câu trả lời
        </p>
        <h2 className="mt-1 text-2xl font-bold tracking-tight text-[#12324D]">
          Phân tích pháp lý
        </h2>
      </div>

      <div className="space-y-5 text-[17px] leading-[1.78] text-[#1F2937]">
        {blocks.map((block, index) => {
          if (block.type === "heading") {
            const HeadingTag = block.level === 1 ? "h2" : "h3";
            return (
              <HeadingTag
                key={index}
                className="mt-8 border-t border-[#EAF1F8] pt-5 text-xl font-bold tracking-tight text-[#1E6FB8] first:mt-0 first:border-t-0 first:pt-0"
              >
                {block.text}
              </HeadingTag>
            );
          }

          if (block.type === "list") {
            return (
              <ul
                key={index}
                className={`space-y-2 rounded-xl px-5 py-4 ${
                  isWarningSection(block.section)
                    ? "border border-[#FAD79A] bg-[#FFF8E8] text-[#6F4A00]"
                    : "bg-[#F8FBFF]"
                }`}
              >
                {block.items.map((item, itemIndex) => (
                  <li key={itemIndex} className="ml-4 list-disc pl-1">
                    {renderInline(item)}
                  </li>
                ))}
              </ul>
            );
          }

          return (
            <p
              key={index}
              className={`${
                isWarningSection(block.section)
                  ? "rounded-xl border border-[#FAD79A] bg-[#FFF8E8] px-5 py-4 text-[#6F4A00]"
                  : ""
              }`}
            >
              {renderInline(block.text)}
            </p>
          );
        })}
      </div>
    </section>
  );
}
