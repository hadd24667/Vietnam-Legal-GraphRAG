/**
 * Main container layout component.
 */

"use client";

interface MainContainerProps {
  children: React.ReactNode;
}

export function MainContainer({ children }: MainContainerProps) {
  return (
    <main className="w-full min-h-[calc(100vh-200px)] bg-gradient-to-b from-[#F8FBFF] to-[#FFFFFF]">
      <div className="max-w-7xl mx-auto px-6 py-8">
        {children}
      </div>
    </main>
  );
}
