/**
 * Main container layout component.
 */

"use client";

interface MainContainerProps {
  children: React.ReactNode;
}

export function MainContainer({ children }: MainContainerProps) {
  return (
    <main className="w-full min-h-[calc(100vh-200px)] bg-gradient-to-b from-[#EEF7FF] via-[#F8FBFF] to-white">
      <div className="mx-auto max-w-[1180px] px-4 py-8 sm:px-6 lg:py-10">
        {children}
      </div>
    </main>
  );
}
