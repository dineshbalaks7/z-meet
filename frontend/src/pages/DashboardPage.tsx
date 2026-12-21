import { ArrowUpRight, MessageSquareText, Search } from "lucide-react";
import { Link } from "react-router-dom";
import { JoinMeetingForm } from "../components/meetings/JoinMeetingForm";
import { MeetingList } from "../components/meetings/MeetingList";

export function DashboardPage() {
  return (
    <div className="dashboard-page">
      <header className="page-intro">
        <span className="eyebrow">A LITTLE CLARITY FOR THE DAY AHEAD</span>
        <h1>
          Your meetings,{" "}
          <br />
          <em>made meaningful.</em>
        </h1>
        <p>
          Capture conversations, discover important decisions
          <br className="desktop-break" /> and keep every action item within
          reach.
        </p>
      </header>
      <section className="quick-meeting">
        <JoinMeetingForm compact />
      </section>
      <MeetingList compact />
      <div className="dashboard-shortcuts">
        <Link to="/assistant">
          <span className="feature-icon lilac" aria-hidden="true">
            <MessageSquareText size={22} />
          </span>
          <div>
            <h3>A question on your mind?</h3>
            <p>Ask your indexed meeting knowledge.</p>
          </div>
          <ArrowUpRight size={18} aria-hidden="true" />
        </Link>
        <Link to="/search">
          <span className="feature-icon sage" aria-hidden="true">
            <Search size={22} />
          </span>
          <div>
            <h3>Find the words that matter.</h3>
            <p>Search the original conversation.</p>
          </div>
          <ArrowUpRight size={18} aria-hidden="true" />
        </Link>
      </div>
    </div>
  );
}
