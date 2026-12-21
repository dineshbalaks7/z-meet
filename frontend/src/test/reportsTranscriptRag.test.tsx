import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import {
  envelope,
  httpError,
  renderRoute,
  setupStrictMockApi,
  TEST_BOT_ID,
  testAnswer,
  testSearchResult,
} from "./mockApi";

describe("Reports, transcript viewer, evidence, RAG chat, search, settings, and legacy routes", () => {
  it("navigates report sections with keyboard without losing focus, separates proposals, and jumps to multilingual evidence", async () => {
    setupStrictMockApi();
    const user = userEvent.setup();
    renderRoute(`/meetings/${TEST_BOT_ID}`);

    await waitFor(() => {
      expect(
        screen.getByRole("tab", { name: "Overview" })
      ).toBeInTheDocument();
    });

    // Keyboard navigation on tablist keeps focus on the newly selected tab
    const overviewTab = screen.getByRole("tab", { name: "Overview" });
    overviewTab.focus();
    await user.keyboard("{ArrowRight}");
    const transcriptTab = screen.getByRole("tab", { name: "Transcript" });
    expect(transcriptTab).toHaveAttribute("aria-selected", "true");
    expect(transcriptTab).toHaveFocus();

    // Multilingual Tamil & Hindi text preserved, search highlights, speaker filter works
    expect(
      screen.getByText(/டாஷ்போர்டு இரண்டு வினாடிக்குள் லோட் ஆகணும்/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/हमें मोबाइल पर भी रिपोर्ट आसानी से पढ़नी चाहिए/i)
    ).toBeInTheDocument();

    await user.type(screen.getByLabelText(/search transcript/i), "Excel");
    expect(screen.getByText("2 of 7 segments")).toBeInTheDocument();
    expect(document.querySelectorAll("mark")[0]).toHaveTextContent(/excel/i);

    await user.clear(screen.getByLabelText(/search transcript/i));
    await user.selectOptions(
      screen.getByLabelText(/filter by speaker/i),
      "Speaker 3"
    );
    expect(screen.getByText("1 of 7 segments")).toBeInTheDocument();

    // Action items preserve missing owner/deadline/status labels
    await user.click(screen.getByRole("tab", { name: "Action Items" }));
    expect(screen.getByText("Unassigned")).toBeInTheDocument();
    expect(screen.getByText("No due date")).toBeInTheDocument();
    expect(screen.getByText("Unknown")).toBeInTheDocument();

    // More insights menu opens and switches to Decisions, keeping confirmed separate from proposals
    const moreSummary = screen.getByText("More insights");
    await user.click(moreSummary);
    await user.click(screen.getByRole("menuitem", { name: "Decisions" }));

    expect(
      screen.getByRole("heading", { name: "Confirmed decisions" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /proposals & pending decisions/i })
    ).toBeInTheDocument();

    // Evidence viewer opens on desktop and jumps to transcript segment
    const evidenceBtns = screen.getAllByRole("button", {
      name: /view evidence/i,
    });
    await user.click(evidenceBtns[0]);
    const evidenceAside = screen.getByRole("complementary", {
      name: /supporting evidence/i,
    });
    expect(evidenceAside).toBeInTheDocument();

    await user.click(
      within(evidenceAside).getByRole("button", { name: /view in transcript/i })
    );
    expect(
      screen.getByRole("tab", { name: "Transcript" })
    ).toHaveAttribute("aria-selected", "true");

    // Risks & Follow-up recommendations distinguish AI-generated suggestions
    await user.click(screen.getByText("More insights"));
    await user.click(screen.getByRole("menuitem", { name: /risks & blockers/i }));
    expect(
      screen.getAllByText(/ai-generated mitigation suggestion/i).length
    ).toBeGreaterThan(0);
    expect(screen.getByText(/severity not stated/i)).toBeInTheDocument();
    expect(screen.getByText(/high severity/i)).toBeInTheDocument();
  });

  it("opens narrow-screen evidence drawer as dialog and closes on Escape", async () => {
    vi.mocked(window.matchMedia).mockImplementation((query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));

    setupStrictMockApi();
    const user = userEvent.setup();
    renderRoute(`/meetings/${TEST_BOT_ID}`);

    await waitFor(() => {
      expect(screen.getAllByRole("button", { name: /view evidence/i }).length).toBeGreaterThan(0);
    });

    await user.click(
      screen.getAllByRole("button", { name: /view evidence/i })[0]
    );
    expect(
      screen.getByRole("dialog", { name: /supporting evidence/i })
    ).toBeInTheDocument();

    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("prefills suggested chat questions without sending, blocks duplicate in-flight asks, and restores text on failure", async () => {
    let askCalls = 0;
    let resolveAsk!: (value: unknown) => void;

    const mock = setupStrictMockApi({
      "POST /meeting-rag/ask": () => {
        askCalls += 1;
        if (askCalls === 1) {
          return new Promise(resolve => {
            resolveAsk = resolve;
          });
        }
        throw httpError(503, "Groq unavailable");
      },
    });

    const user = userEvent.setup();
    renderRoute("/assistant");

    await waitFor(() => {
      expect(
        screen.getByRole("heading", {
          level: 1,
          name: /every meeting.*a clearer answer/i,
        })
      ).toBeInTheDocument();
    });

    // Opening chat sends zero /ask calls
    expect(
      mock.calls.filter(c => c.url.includes("/meeting-rag/ask"))
    ).toHaveLength(0);

    // Suggested question prefills without sending
    await user.click(
      screen.getByRole("button", { name: /what decisions were made/i })
    );
    const textarea = screen.getByLabelText(/ask a question about your meetings/i);
    expect(textarea).toHaveValue("What decisions were made?");
    expect(askCalls).toBe(0);

    // Explicit submit + duplicate submit attempt while in-flight
    const sendBtn = screen.getByRole("button", { name: /send question/i });
    await user.click(sendBtn);
    expect(sendBtn).toBeDisabled();
    expect(askCalls).toBe(1);

    resolveAsk(envelope(testAnswer));
    await waitFor(() => {
      expect(
        screen.getByText(/excel export was confirmed for release 1/i)
      ).toBeInTheDocument();
    });

    // Open citation evidence
    await user.click(
      screen.getByRole("button", {
        name: /q1 multilingual alignment & delivery sync/i,
      })
    );
    expect(
      screen.getByRole("complementary", { name: /supporting evidence/i })
    ).toBeInTheDocument();

    // Failed ask restores question text without auto-retrying
    await user.type(textarea, "Who owns staging?");
    await user.click(screen.getByRole("button", { name: /send question/i }));
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/groq unavailable/i);
    });
    expect(textarea).toHaveValue("Who owns staging?");
    expect(askCalls).toBe(2);
  });

  it("submits historical search explicitly using retrieval-only endpoint", async () => {
    let searchCalls = 0;
    const mock = setupStrictMockApi({
      "POST /meeting-rag/search": () => {
        searchCalls += 1;
        return envelope(testSearchResult);
      },
    });

    const user = userEvent.setup();
    renderRoute("/search");

    const input = screen.getByLabelText(/search historical meetings/i);
    await user.type(input, "டேஷ்போர்டு");
    expect(searchCalls).toBe(0); // Never searches on keystroke

    await user.click(screen.getByRole("button", { name: /^search$/i }));
    await waitFor(() => {
      expect(screen.getByText(/1 source found/i)).toBeInTheDocument();
    });
    expect(searchCalls).toBe(1);
    expect(
      mock.calls.filter(c => c.url.includes("/meeting-rag/ask"))
    ).toHaveLength(0);
  });

  it("persists theme preferences and shows read-only configuration on /settings", async () => {
    const mock = setupStrictMockApi();
    const user = userEvent.setup();
    renderRoute("/settings");

    await waitFor(() => {
      expect(screen.getByText(/gemini-embedding-001/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/zmeet_meeting_knowledge/i)).toBeInTheDocument();
    expect(screen.getByText(/persistent bm25/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /dark/i }));
    expect(localStorage.getItem("z-meet-theme")).toBe("dark");
    expect(document.documentElement).toHaveClass("dark");

    await user.click(screen.getByRole("button", { name: /system/i }));
    expect(localStorage.getItem("z-meet-theme")).toBe("system");

    expect(mock.mutationCalls()).toHaveLength(0);
  });

  it("supports legacy /action-items, /requirements, and /decisions routes read-only", async () => {
    const mock = setupStrictMockApi();
    const user = userEvent.setup();

    for (const [path, expectedHeading] of [
      ["/action-items", /action items in context/i],
      ["/requirements", /requirements in context/i],
      ["/decisions", /decisions in context/i],
    ] as const) {
      const view = renderRoute(path);
      expect(
        screen.getByRole("heading", { level: 1, name: expectedHeading })
      ).toBeInTheDocument();

      await waitFor(() => {
        expect(
          screen.getByRole("option", {
            name: /q1 multilingual alignment & delivery sync/i,
          })
        ).toBeInTheDocument();
      });

      await user.selectOptions(
        screen.getByLabelText(/^meeting$/i),
        TEST_BOT_ID
      );
      await waitFor(() => {
        expect(
          screen.getByRole("link", { name: /full meeting/i })
        ).toBeInTheDocument();
      });
      view.unmount();
    }

    expect(mock.mutationCalls()).toHaveLength(0);
  });
});
