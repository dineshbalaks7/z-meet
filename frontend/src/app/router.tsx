import { createBrowserRouter } from "react-router-dom";
import type { RouteObject } from "react-router-dom";
import { AppLayout } from "../components/layout/AppLayout";
import { ActionItemsPage } from "../pages/ActionItemsPage";
import { AssistantPage } from "../pages/AssistantPage";
import { DashboardPage } from "../pages/DashboardPage";
import { DecisionsPage } from "../pages/DecisionsPage";
import { LandingPage } from "../pages/LandingPage";
import { MeetingDetailsPage } from "../pages/MeetingDetailsPage";
import { MeetingHistoryPage } from "../pages/MeetingHistoryPage";
import { NewMeetingPage } from "../pages/NewMeetingPage";
import { NotFoundPage } from "../pages/NotFoundPage";
import { RequirementsPage } from "../pages/RequirementsPage";
import { SampleReportPage } from "../pages/SampleReportPage";
import { SearchMeetingsPage } from "../pages/SearchMeetingsPage";
import { SettingsPage } from "../pages/SettingsPage";

export const routes: RouteObject[] = [
  { path: "/welcome", element: <LandingPage /> },
  { path: "/sample", element: <SampleReportPage /> },
  { path: "/meetings/preview", element: <SampleReportPage /> },
  {
    element: <AppLayout />,
    children: [
      { path: "/", element: <DashboardPage /> },
      { path: "/workspace", element: <DashboardPage /> },
      { path: "/meetings/new", element: <NewMeetingPage /> },
      { path: "/meetings", element: <MeetingHistoryPage /> },
      { path: "/meetings/:meetingId", element: <MeetingDetailsPage /> },
      { path: "/action-items", element: <ActionItemsPage /> },
      { path: "/requirements", element: <RequirementsPage /> },
      { path: "/decisions", element: <DecisionsPage /> },
      { path: "/assistant", element: <AssistantPage /> },
      { path: "/search", element: <SearchMeetingsPage /> },
      { path: "/settings", element: <SettingsPage /> },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
];

export const router = createBrowserRouter(routes);
