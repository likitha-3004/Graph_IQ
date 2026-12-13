import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "GraphIQ — B2B Influencer Intelligence",
  description:
    "B2B influencer selection by budgeted influence maximization (CELF / CELF++), community analysis and Monte Carlo Independent Cascade evaluation.",
  keywords: ["B2B", "influencer marketing", "graph algorithms", "influence maximization", "campaign optimization", "submodular", "independent cascade"],
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark h-full antialiased">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="min-h-screen bg-bg selection:bg-accent selection:text-on-accent overflow-x-hidden">
        {children}
      </body>
    </html>
  );
}
