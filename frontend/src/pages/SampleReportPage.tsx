import { useEffect } from "react";
import {
  ArrowLeft,
  ArrowUpRight,
  CalendarDays,
  Clock3,
  Globe2,
  Users,
} from "lucide-react";
import { Link } from "react-router-dom";
import { Logo } from "../components/brand/Logo";
import { SampleChat } from "../components/demo/ProductPreview";
import { ReportViewer } from "../components/reports/ReportViewer";
import { sampleReport } from "../demo/sample";

export function SampleReportPage() {
  useEffect(() => {
    document.title = "Sample Report — Z-Meet";
  }, []);

  return (
    <div className="sample-page">
      <header className="public-header">
        <Logo />
        <Link className="btn btn-primary" to="/">
          Open workspace <ArrowUpRight size={15} aria-hidden="true" />
        </Link>
      </header>
      <main className="sample-page-main">
        <Link className="back-link" to="/welcome">
          <ArrowLeft size={15} aria-hidden="true" />
          Back to Z-Meet
        </Link>
        <div className="sample-notice">
          <span className="sample-label">Fictional sample data</span>
          <p>
            Explore every section locally. This sample makes no backend or model
            requests.
          </p>
        </div>
        <header className="meeting-header">
          <span className="eyebrow">YOUR MEETING, MADE MEANINGFUL</span>
          <h1>{sampleReport.minutes.title}</h1>
          <div className="meeting-meta">
            <span>
              <CalendarDays size={15} aria-hidden="true" />
              12 Dec 2026
            </span>
            <span>
              <Clock3 size={15} aria-hidden="true" />
              26 min
            </span>
            <span>
              <Users size={15} aria-hidden="true" />3 speakers
            </span>
            <span>
              <Globe2 size={15} aria-hidden="true" />
              English, Tamil &amp; Hindi
            </span>
          </div>
        </header>
        <ReportViewer report={sampleReport} ask={<SampleChat />} />
      </main>
    </div>
  );
}
