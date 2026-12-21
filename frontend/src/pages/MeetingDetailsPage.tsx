import { useParams } from "react-router-dom";
import { isUuid } from "../lib/format";
import { Empty } from "../components/ui/Primitives";
import { LinkButton } from "../components/ui/Button";
import { LiveMeetingPage } from "./LiveMeetingPage";
export function MeetingDetailsPage() { const { meetingId } = useParams(); return meetingId && isUuid(meetingId) ? <LiveMeetingPage key={meetingId} botId={meetingId}/> : <Empty title="That meeting address isn’t valid" description="Open a meeting using its bot UUID, or choose one from your meeting list." action={<LinkButton to="/meetings">View meetings</LinkButton>}/>; }
