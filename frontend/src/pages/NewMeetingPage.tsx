import { AudioLines, FileCheck2, Globe2, Video } from "lucide-react";
import { JoinMeetingForm } from "../components/meetings/JoinMeetingForm";

export function NewMeetingPage() {
  return (
    <div className="new-meeting-page">
      <header className="page-intro">
        <span className="eyebrow">MAKE ROOM FOR THE CONVERSATION</span>
        <h1>
          Be present.{" "}
          <br />
          <em>We’ll keep the context.</em>
        </h1>
        <p>
          Add your meeting link to invite the recording bot.{" "}
          <br />
          When recording ends, transcription, insights and searchable meeting
          knowledge are prepared automatically.
        </p>
      </header>
      <section className="new-meeting-card">
        <div className="new-meeting-icon" aria-hidden="true">
          <Video size={27} strokeWidth={1.4} />
        </div>
        <h2>Where are we meeting?</h2>
        <p className="muted">Google Meet, Microsoft Teams and Zoom</p>
        <JoinMeetingForm />
      </section>
      <div className="new-meeting-notes">
        <article>
          <AudioLines size={20} aria-hidden="true" />
          <h3>Capture the conversation</h3>
          <p>
            The bot requests admission and records when the meeting permits it.
          </p>
        </article>
        <article>
          <Globe2 size={20} aria-hidden="true" />
          <h3>Keep every language</h3>
          <p>Original speech and anonymous speaker labels stay intact.</p>
        </article>
        <article>
          <FileCheck2 size={20} aria-hidden="true" />
          <h3>Review, then move forward</h3>
          <p>
            Your report and searchable meeting knowledge are prepared automatically.
          </p>
        </article>
      </div>
    </div>
  );
}
