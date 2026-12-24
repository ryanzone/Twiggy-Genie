// The frame around every page.
import { IBM_Plex_Mono, Instrument_Sans } from "next/font/google";
import "./globals.css";

// Both fonts are downloaded at build time and served by us.
const sans = Instrument_Sans({ subsets: ["latin"], variable: "--sans" });
const mono = IBM_Plex_Mono({ subsets: ["latin"], weight: ["400", "500"], variable: "--mono" });

export const metadata = { title: "Twiggy Genie" };

// Runs before the page is drawn, so a dark-mode visitor never sees a white flash.
const SET_THEME = `var c = localStorage.getItem("theme") || "system";
document.documentElement.dataset.theme =
  c === "system" ? (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light") : c;`;

export default function RootLayout({ children }) {
  return (
    <html lang="en" className={`${sans.variable} ${mono.variable}`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: SET_THEME }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
