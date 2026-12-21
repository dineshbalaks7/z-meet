import { useSearchParams } from "react-router-dom";
import { ChatWorkspace } from "../components/assistant/ChatWorkspace";
import { isUuid } from "../lib/format";
import { Empty } from "../components/ui/Primitives";
export function AssistantPage() { const [params] = useSearchParams(); const meeting = params.get("meeting"); if (meeting && !isUuid(meeting)) return <Empty title="Choose a valid meeting" description="The selected meeting scope must be a bot UUID."/>; return <ChatWorkspace key={meeting || "workspace"} botId={meeting || undefined}/>; }
