import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { OperatorGate } from "@/components/auth/operator-gate";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Solana Sentinel | Security Operations",
  description:
    "Autonomous blockchain threat intelligence for monitoring and investigating Solana activity.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full bg-[#060a11] text-slate-100">
        <OperatorGate>{children}</OperatorGate>
      </body>
    </html>
  );
}
