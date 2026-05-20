/**
 * App header component.
 */

"use client";

export function AppHeader() {
  return (
    <header className="w-full border-b border-[#CFE0F2] bg-white/85 backdrop-blur">
      <div className="mx-auto max-w-[1180px] px-4 py-5 sm:px-6">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#12324D] sm:text-3xl">
              BLHS Legal GraphRAG
            </h1>
            <p className="mt-1 text-sm leading-6 text-[#5B6472]">
              Vietnamese Criminal Law QA with grounded citations
            </p>
          </div>
          <div className="rounded-full border border-[#CFE0F2] bg-[#F8FBFF] px-3 py-1 text-right">
            <p className="text-xs font-medium text-[#5B6472]">v1.0.0</p>
          </div>
        </div>
      </div>
    </header>
  );
}
