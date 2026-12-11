import type { Metadata } from "next";
import { Inter, JetBrains_Mono, Noto_Serif } from "next/font/google";
import "./globals.css";
import { OfficeProvider } from "@/lib/office-context";
import { AppShell } from "@/components/layout/AppShell";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-jetbrains-mono",
  display: "swap",
});

// v7 Daftar UI: serif for the Morning Gazette masthead, headlines and stamps only
const notoSerif = Noto_Serif({
  subsets: ["latin"],
  weight: ["600", "700"],
  variable: "--font-noto-serif",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Yuva Sangrakshan Yojana — Local Job-Hunt Office",
  description:
    "Warm parchment local-first AI job-hunt office powered by Vidhayak Ji, Collector Sahab, and PA Sir.",
};

const THEME_INIT_SCRIPT = `(function(){try{var t=localStorage.getItem("ysy_theme");if(t==="dark"){document.documentElement.classList.add("dark");document.documentElement.setAttribute("data-theme","dark");}else{document.documentElement.classList.remove("dark");document.documentElement.setAttribute("data-theme","light");}}catch(e){}})();`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${inter.variable} ${jetbrainsMono.variable} ${notoSerif.variable}`}
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="bg-[#F5F3EE] text-[#1C1917] font-sans antialiased overflow-hidden">
        <OfficeProvider>
          <AppShell>{children}</AppShell>
        </OfficeProvider>
      </body>
    </html>
  );
}
