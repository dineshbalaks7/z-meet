import { useEffect, useState } from "react";
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  AudioLines,
  BookOpen,
  CheckSquare2,
  FileCheck2,
  Globe2,
  Link2,
  Menu,
  MessageSquareText,
  Quote,
  Search,
  Sparkles,
} from "lucide-react";
import { Link } from "react-router-dom";
import { Logo, Mark } from "../components/brand/Logo";
import { ProductPreview } from "../components/demo/ProductPreview";
import { Dialog, IconButton } from "../components/ui/Primitives";

const features = [
  {
    icon: Globe2,
    title: "Every language. Every voice.",
    text: "Keep the conversation in its original language, with speaker-aware transcripts and timestamps.",
    className: "peach",
  },
  {
    icon: FileCheck2,
    title: "Decisions you can point to.",
    text: "Separate confirmed decisions from proposals, and return to the words that support them.",
    className: "sage",
  },
  {
    icon: CheckSquare2,
    title: "Less ambiguity. More action.",
    text: "See requirements, owners, deadlines, risks and open questions in one considered report.",
    className: "lilac",
  },
  {
    icon: Search,
    title: "Your meetings, within reach.",
    text: "Search indexed conversations or ask a question. Get answers with original meeting evidence.",
    className: "peach",
  },
];

export function LandingPage() {
  const [menu, setMenu] = useState(false);

  useEffect(() => {
    document.title = "Z-Meet — Every conversation. Clear intelligence.";
  }, []);

  return (
    <div className="landing-root">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <header className="public-header">
        <Logo />
        <nav className="public-nav" aria-label="Primary">
          <a href="#how-it-works">How it works</a>
          <a href="#features">Features</a>
          <a href="#sample-report">Sample report</a>
        </nav>
        <Link to="/" className="btn btn-primary public-workspace">
          Open workspace <ArrowUpRight size={15} aria-hidden="true" />
        </Link>
        <IconButton
          label="Open menu"
          className="public-mobile-menu"
          aria-expanded={menu}
          onClick={() => setMenu(true)}
        >
          <Menu size={21} aria-hidden="true" />
        </IconButton>
      </header>
      <Dialog drawer open={menu} onClose={() => setMenu(false)} title="Explore Z-Meet">
        <nav className="mobile-public-links" aria-label="Mobile primary">
          <a href="#how-it-works" onClick={() => setMenu(false)}>
            How it works
          </a>
          <a href="#features" onClick={() => setMenu(false)}>
            Features
          </a>
          <Link to="/sample" onClick={() => setMenu(false)}>
            Sample report
          </Link>
          <Link className="btn btn-primary" to="/" onClick={() => setMenu(false)}>
            Open workspace <ArrowUpRight size={16} aria-hidden="true" />
          </Link>
        </nav>
      </Dialog>
      <main id="main">
        <section className="hero">
          <div className="hero-wash" aria-hidden="true" />
          <div className="hero-content">
            <span className="hero-eyebrow">
              <span className="mini-wave" aria-hidden="true">
                <i />
                <i />
                <i />
                <i />
                <i />
              </span>
              EVERY CONVERSATION. CLEAR INTELLIGENCE.
            </span>
            <h1>
              Know what your{" "}
              <br />
              meeting <em>decided.</em>
            </h1>
            <p>
              Turn conversations into clarity with speaker-aware transcripts,
              <br className="desktop-break" /> actionable meeting intelligence
              and searchable business knowledge.
            </p>
            <div className="hero-actions">
              <Link className="btn btn-primary btn-large" to="/">
                Open workspace <ArrowUpRight size={17} aria-hidden="true" />
              </Link>
              <a className="btn btn-secondary btn-large" href="#sample-report">
                View sample report <ArrowDown size={16} aria-hidden="true" />
              </a>
            </div>
            <div className="hero-caption">
              <span className="language-dot" aria-hidden="true" />
              English. Tamil. Hindi. And the conversations in between.
            </div>
          </div>
          <div className="hero-wave" aria-hidden="true">
            {Array.from({ length: 47 }, (_, i) => (
              <span
                key={i}
                style={{
                  height: `${
                    8 +
                    Math.abs(Math.sin(i * 1.7) * Math.cos(i * 0.23)) * 65
                  }px`,
                  animationDelay: `${i * -0.07}s`,
                }}
              />
            ))}
          </div>
        </section>
        <section
          className="preview-section"
          aria-labelledby="sample-preview-heading"
        >
          <h2 id="sample-preview-heading" className="sr-only">
            Interactive product preview
          </h2>
          <ProductPreview />
          <p className="preview-disclaimer">
            <Quote size={13} aria-hidden="true" />A fictional meeting. A real
            feel for the workflow. No backend requests.
          </p>
        </section>
        <section className="how-section public-section" id="how-it-works">
          <div className="public-section-heading">
            <span className="eyebrow">FROM CONVERSATION TO CLARITY</span>
            <h2>
              Good meetings deserve{" "}
              <br />
              <em>a better after.</em>
            </h2>
            <p>
              Keep the conversation flowing.{" "}
              <br />
              Give the important parts somewhere to land.
            </p>
          </div>
          <div className="workflow-steps">
            {[
              {
                icon: Link2,
                title: "Add a meeting link",
                text: "Bring Z-Meet into your Google Meet, Teams or Zoom conversation.",
              },
              {
                icon: AudioLines,
                title: "Capture every voice",
                text: "Retrieve the recording and transcribe it with speakers and timestamps.",
              },
              {
                icon: Sparkles,
                title: "Find the intelligence",
                text: "Generate a structured report of scope, decisions, actions and open questions.",
              },
              {
                icon: MessageSquareText,
                title: "Keep the clarity",
                text: "Index the meeting, ask questions and go straight to the supporting evidence.",
              },
            ].map(({ icon: Icon, title, text }, i) => (
              <article key={title}>
                <span className="step-number">0{i + 1}</span>
                <div className="step-icon" aria-hidden="true">
                  <Icon size={22} strokeWidth={1.5} />
                </div>
                <h3>{title}</h3>
                <p>{text}</p>
              </article>
            ))}
          </div>
          <p className="small muted workflow-note">
            You stay in control. Recording, transcription, AI generation and
            indexing start with your explicit action.
          </p>
        </section>
        <section className="features-section public-section" id="features">
          <div className="public-section-heading">
            <span className="eyebrow">
              A LITTLE LESS FOLLOW-UP. A LOT MORE FOCUS.
            </span>
            <h2>
              Built around what{" "}
              <br />
              <em>comes next.</em>
            </h2>
            <p>
              From the exact words someone used{" "}
              <br />
              to the work you need to move forward.
            </p>
          </div>
          <div className="feature-grid">
            {features.map(({ icon: Icon, title, text, className }) => (
              <article key={title}>
                <span className={`feature-icon ${className}`} aria-hidden="true">
                  <Icon size={24} strokeWidth={1.5} />
                </span>
                <h3>{title}</h3>
                <p>{text}</p>
              </article>
            ))}
          </div>
        </section>
        <section className="landing-closing">
          <Mark />
          <h2>
            Meetings end.{" "}
            <br />
            <em>Clarity stays.</em>
          </h2>
          <p>Your next conversation could be your clearest yet.</p>
          <Link className="btn btn-primary btn-large" to="/">
            Open your workspace <ArrowRight size={17} aria-hidden="true" />
          </Link>
        </section>
      </main>
      <footer className="public-footer">
        <div>
          <Logo />
          <p>Every conversation. Clear intelligence.</p>
        </div>
        <nav aria-label="Footer">
          <Link to="/sample">
            <BookOpen size={15} aria-hidden="true" />
            Sample report
          </Link>
          <a href="#how-it-works">How it works</a>
          <Link to="/">
            Workspace <ArrowUpRight size={14} aria-hidden="true" />
          </Link>
        </nav>
        <p className="small muted">
          Made for the conversations that move work forward.
        </p>
      </footer>
    </div>
  );
}
