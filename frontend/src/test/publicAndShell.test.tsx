import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { httpError, renderRoute, setupStrictMockApi } from "./mockApi";

describe("Public pages, shell navigation, and route preservation", () => {
  it("renders landing page (/welcome) with zero API requests and working preview tabs", async () => {
    const mock = setupStrictMockApi();
    const user = userEvent.setup();
    renderRoute("/welcome");

    expect(
      screen.getByRole("heading", { level: 1, name: /know what your meeting decided/i })
    ).toBeInTheDocument();
    expect(screen.getAllByText(/fictional sample data/i).length).toBeGreaterThan(0);

    // Interactive product preview tabs work locally without any backend requests
    await user.click(screen.getByRole("tab", { name: "Transcript" }));
    expect(
      screen.getByText(/users should be able to export their filtered view/i)
    ).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: "Action Items" }));
    expect(
      screen.getByRole("heading", { name: /complete the export api/i })
    ).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /ask ai/i }));
    expect(
      screen.getByText(/excel export is confirmed for the first release/i)
    ).toBeInTheDocument();

    // Mobile public menu opens and closes cleanly
    await user.click(screen.getByRole("button", { name: /open menu/i }));
    expect(screen.getByRole("dialog", { name: /explore z-meet/i })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /close dialog/i }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    expect(mock.calls).toHaveLength(0);
  });

  it("renders /sample and /meetings/preview with zero API requests", () => {
    const mock = setupStrictMockApi();
    const first = renderRoute("/sample");
    expect(
      screen.getByRole("heading", {
        level: 1,
        name: /product planning & delivery discussion/i,
      })
    ).toBeInTheDocument();
    first.unmount();

    renderRoute("/meetings/preview");
    expect(
      screen.getByRole("heading", {
        level: 1,
        name: /product planning & delivery discussion/i,
      })
    ).toBeInTheDocument();
    expect(mock.calls).toHaveLength(0);
  });

  it("persists desktop sidebar collapse and handles mobile navigation drawer", async () => {
    setupStrictMockApi();
    const user = userEvent.setup();
    renderRoute("/");

    await waitFor(() => {
      expect(screen.getByText(/local workspace connected/i)).toBeInTheDocument();
    });

    const collapseBtn = screen.getByRole("button", { name: /collapse sidebar/i });
    await user.click(collapseBtn);
    expect(localStorage.getItem("z-meet-sidebar-collapsed")).toBe("true");
    expect(
      screen.getByRole("button", { name: /expand sidebar/i })
    ).toBeInTheDocument();

    const mobileOpen = screen.getByRole("button", {
      name: /open workspace navigation/i,
    });
    await user.click(mobileOpen);
    expect(
      screen.getByRole("dialog", { name: /your workspace/i })
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /close dialog/i }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("handles offline API health and unavailable meeting list gracefully", async () => {
    setupStrictMockApi({
      "GET /health": () => {
        throw httpError(503, "Backend unavailable");
      },
      "GET /meeting-rag/meetings?offset=0&limit=100": () => {
        throw httpError(503, "RAG service offline");
      },
    });

    renderRoute("/meetings");
    await waitFor(() => {
      expect(screen.getByText(/backend offline/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("alert")).toHaveTextContent(/rag service offline/i);
    expect(
      screen.getByRole("button", { name: /try loading again/i })
    ).toBeInTheDocument();
  });

  it("preserves legacy /workspace alias and unknown route fallback", async () => {
    setupStrictMockApi();
    const first = renderRoute("/workspace");
    await waitFor(() => {
      expect(
        screen.getByRole("heading", {
          level: 1,
          name: /your meetings, made meaningful/i,
        })
      ).toBeInTheDocument();
    });
    first.unmount();

    renderRoute("/does-not-exist");
    expect(
      screen.getByRole("heading", { name: /this page could not be found/i })
    ).toBeInTheDocument();
  });
});
