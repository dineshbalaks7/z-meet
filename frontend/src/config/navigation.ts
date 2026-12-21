import {
  Bot,
  CheckSquare2,
  FileCheck2,
  Files,
  History,
  LayoutDashboard,
  Plus,
  Settings,
} from "lucide-react";

export const navigation = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/meetings/new", label: "New Meeting", icon: Plus },
  { to: "/meetings", label: "Meeting History", icon: History },
  { to: "/action-items", label: "Action Items", icon: CheckSquare2 },
  { to: "/requirements", label: "Requirements", icon: Files },
  { to: "/decisions", label: "Decisions", icon: FileCheck2 },
  { to: "/assistant", label: "AI Meeting Assistant", icon: Bot },
  { to: "/settings", label: "Settings", icon: Settings },
];
