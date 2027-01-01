import "./globals.css";
import NetworkBg from "@/components/NetworkBg";

export const metadata = { title: "SADO 365 — panel", icons: { icon: "/logo.png" } };

// Sahifa chizilishidan oldin mavzuni qo'yadi (miltillash bo'lmasligi uchun)
const themeScript = `(function(){try{var t=localStorage.getItem('theme');if(!t)t=matchMedia('(prefers-color-scheme: light)').matches?'light':'dark';document.documentElement.dataset.theme=t}catch(e){document.documentElement.dataset.theme='dark'}})()`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="uz" data-theme="dark" suppressHydrationWarning>
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body>
        <NetworkBg />
        <div className="relative z-10">{children}</div>
      </body>
    </html>
  );
}
