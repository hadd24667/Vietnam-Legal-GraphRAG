/**
 * App header component.
 */

"use client";

export function AppHeader() {
  return (
    <header className="w-full border-b border-[#D9E6F2] bg-gradient-to-r from-[#DCEEFF] via-white to-[#EAF6FF]">
      <div className="max-w-7xl mx-auto px-6 py-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold text-[#1F2937]">
              BLHS Legal GraphRAG
            </h1>
            <p className="text-[#5B6472] text-sm mt-1">
              Vietnamese Criminal Law QA with grounded citations
            </p>
          </div>
          <div className="text-right">
            <p className="text-xs text-[#5B6472]">v1.0.0</p>
          </div>
        </div>
      </div>
    </header>
  );
}
