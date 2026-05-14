/**
 * Answer display panel component.
 */

"use client";

interface AnswerPanelProps {
  answer: string;
  isLoading: boolean;
}

export function AnswerPanel({ answer, isLoading }: AnswerPanelProps) {
  if (isLoading) {
    return (
      <div className="w-full bg-white rounded-lg border border-[#D9E6F2] p-6 shadow-sm">
        <div className="flex items-center justify-center gap-3">
          <div className="w-2 h-2 bg-[#4A90E2] rounded-full animate-pulse"></div>
          <p className="text-[#5B6472]">
            Đang truy xuất căn cứ pháp lý và sinh câu trả lời...
          </p>
        </div>
      </div>
    );
  }

  if (!answer) {
    return (
      <div className="w-full bg-white rounded-lg border border-[#D9E6F2] p-8 text-center shadow-sm">
        <div className="text-4xl text-[#DCEEFF] mb-3">📋</div>
        <p className="text-[#5B6472]">
          Nhập câu hỏi pháp luật để bắt đầu tra cứu bằng GraphRAG.
        </p>
      </div>
    );
  }

  return (
    <div className="w-full bg-white rounded-lg border border-[#D9E6F2] p-6 shadow-sm">
      <h3 className="text-lg font-semibold text-[#1F2937] mb-4">Câu trả lời</h3>
      <div className="prose prose-sm max-w-none text-[#1F2937] leading-relaxed">
        {/* Parse citations in answer - simple regex replacement */}
        {answer.split(/(\[\d+\])/g).map((part, idx) => {
          if (/^\[\d+\]$/.test(part)) {
            return (
              <span key={idx} className="bg-[#EAF6FF] text-[#4A90E2] font-semibold px-1 rounded cursor-pointer hover:bg-[#DCEEFF] transition">
                {part}
              </span>
            );
          }
          return <span key={idx}>{part}</span>;
        })}
      </div>
    </div>
  );
}
