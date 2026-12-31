import "@fontsource-variable/manrope/index.css";
import "@fontsource/ibm-plex-mono/latin-500.css";
import "./style.css";
export const metadata = {
  title: "VoltGuardian AI · Station operations",
  description: "Simulated station fault management for HackSmart 2.0",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
