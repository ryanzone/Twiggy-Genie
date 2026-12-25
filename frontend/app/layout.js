// The frame around every page.
import { DynaPuff, IBM_Plex_Mono, Instrument_Sans } from "next/font/google";
import logo from "../assets/Twiggy-light.svg";
import "./textures.css";
import "./globals.css";

// All fonts are downloaded at build time and served by us.
const sans = Instrument_Sans({ subsets: ["latin"], variable: "--sans" });
const mono = IBM_Plex_Mono({ subsets: ["latin"], weight: ["400", "500"], variable: "--mono" });

const brand = DynaPuff({ subsets: ["latin"], variable: "--brand", axes: ["wdth"] });

export const metadata = { title: "Twiggy Genie", icons: { icon: logo.src } };

// Runs before the page is drawn, so a dark-mode visitor never sees a white flash.
const SET_THEME = `var c = localStorage.getItem("theme") || "system";
document.documentElement.dataset.theme =
  c === "system" ? (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light") : c;`;

export default function RootLayout({ children }) {
  return (
    <html lang="en" className={`${sans.variable} ${mono.variable} ${brand.variable}`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: SET_THEME }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
