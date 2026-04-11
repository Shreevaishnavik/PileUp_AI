import { useState } from "react";
import { useNavigate } from "react-router-dom";

const LANGUAGES = [
  { code: "en", label: "English" },
  { code: "hi", label: "हिंदी" },
  { code: "ta", label: "தமிழ்" },
];

const hasClerk = !!(import.meta.env.VITE_CLERK_PUBLISHABLE_KEY?.startsWith("pk_"));

export default function Login() {
  const [lang, setLang] = useState("en");
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-background flex items-center justify-center px-4">
      <div className="w-full max-w-sm">
        {/* Header */}
        <div className="text-center mb-8 animate-slide-in">
          <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-pileup-500 to-pileup-700 flex items-center justify-center mx-auto mb-4 glow-green">
            <span className="text-3xl">🛒</span>
          </div>
          <h1 className="text-3xl font-bold text-gradient">PileUp AI</h1>
          <p className="text-muted-foreground mt-1 text-sm">
            Smart inventory for your shop
          </p>
        </div>

        {/* Language selector */}
        <div className="flex gap-2 justify-center mb-6">
          {LANGUAGES.map((l) => (
            <button
              key={l.code}
              onClick={() => setLang(l.code)}
              className={`px-3 py-1.5 rounded-full text-sm font-medium transition-all ${
                lang === l.code
                  ? "bg-pileup-600 text-white glow-green"
                  : "bg-secondary text-muted-foreground hover:text-foreground"
              }`}
            >
              {l.label}
            </button>
          ))}
        </div>

        {/* Auth */}
        <div className="glass-card p-6">
          {hasClerk ? (
            <ClerkSignIn />
          ) : (
            <div className="text-center space-y-4">
              <p className="text-sm text-muted-foreground">
                Dev Mode — Clerk auth not configured
              </p>
              <button
                onClick={() => navigate("/onboarding")}
                className="w-full py-3 rounded-xl bg-pileup-600 hover:bg-pileup-700 text-white font-semibold transition-colors"
              >
                Enter App →
              </button>
            </div>
          )}
        </div>

        <p className="text-center text-xs text-muted-foreground mt-6">
          PileUp AI • Built for Bharat 🇮🇳
        </p>
      </div>
    </div>
  );
}

// Lazy Clerk component
function ClerkSignIn() {
  try {
    const { SignIn } = require("@clerk/clerk-react");
    return (
      <SignIn
        appearance={{
          elements: {
            rootBox: "w-full",
            card: "bg-transparent shadow-none border-0 p-0",
            headerTitle: "hidden",
            headerSubtitle: "hidden",
            socialButtonsBlockButton: "hidden",
            dividerRow: "hidden",
            formFieldInput:
              "bg-secondary border-border text-foreground placeholder:text-muted-foreground rounded-lg",
            formButtonPrimary:
              "bg-pileup-600 hover:bg-pileup-700 rounded-lg font-semibold",
            footerActionLink: "text-pileup-400",
            identityPreviewText: "text-foreground",
            formHeaderTitle: "text-foreground font-semibold",
          },
        }}
        routing="hash"
        afterSignInUrl="/dashboard"
      />
    );
  } catch {
    return <p className="text-sm text-muted-foreground">Clerk unavailable</p>;
  }
}
