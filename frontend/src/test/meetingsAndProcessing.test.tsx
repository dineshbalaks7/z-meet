import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  envelope,
  httpError,
  MINIMAL_BOT_ID,
  renderRoute,
  setupStrictMockApi,
  TEST_BOT_ID,
  timeoutError,
} from "./mockApi";

describe("Meeting creation, duplicate/ambiguous protection, polling, and missing metadata", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("validates URLs inline, retains user input on failure, and blocks duplicate in-flight joins", async () => {
    let resolveJoin!: (value: unknown) => void;
    let joinCalls = 0;
    const newBotId = "44444444-4444-4444-8444-444444444444";

    setupStrictMockApi({
      "POST /meeting-bot/join": () => {
        joinCalls += 1;
        if (joinCalls === 1) {
          throw httpError(422, "Meeting link rejected by server");
        }
        return new Promise(resolve => {
          resolveJoin = resolve;
        });
      },
      [`GET /meeting-intelligence/${newBotId}`]: () => {
        throw httpError(404, "Not found");
      },
      [`GET /meeting-intelligence/${newBotId}/status`]: () => {
        throw httpError(404, "Not found");
      },
      [`GET /meeting-rag/${newBotId}/index-status`]: () => {
        throw httpError(404, "Not found");
      },
      [`GET /meeting-bot/${newBotId}/status`]: () =>
        envelope({ status: "joining_call" }),
    });

    const user = userEvent.setup();
    renderRoute("/meetings/new");

    const input = screen.getByLabelText(/meeting link/i);
    await user.type(input, "http://meet.google.com/abc-defg-hij");
    await user.click(screen.getByRole("button", { name: /continue/i }));

    expect(screen.getByRole("alert")).toHaveTextContent(
      /enter a valid https google meet, microsoft teams or zoom meeting link/i
    );
    expect(joinCalls).toBe(0);

    await user.clear(input);
    const validUrl = "https://meet.google.com/abc-defg-hij";
    await user.type(input, validUrl);
    await user.click(screen.getByRole("button", { name: /continue/i }));
    expect(joinCalls).toBe(0);
    await user.click(screen.getByRole("button", { name: /join meeting/i }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        /meeting link rejected by server/i
      );
    });
    // Preserves entered URL after failure
    expect(input).toHaveValue(validUrl);

    // Double submit while in-flight triggers only one additional POST
    const form = screen.getByLabelText(/meeting title/i).closest("form")!;
    fireEvent.submit(form);
    fireEvent.submit(form);
    await waitFor(() => {
      expect(joinCalls).toBe(2);
    });

    resolveJoin(envelope({ bot_id: newBotId }));
    await waitFor(() => {
      expect(
        screen.getByRole("heading", { level: 1, name: /untitled meeting/i })
      ).toBeInTheDocument();
    });
  });

  it("treats timeouts and missing-bot-id responses as ambiguous and blocks unguarded resends", async () => {
    let joinCalls = 0;
    const validUrl = "https://zoom.us/j/987654321";

    setupStrictMockApi({
      "POST /meeting-bot/join": () => {
        joinCalls += 1;
        if (joinCalls === 1) {
          throw timeoutError();
        }
        return envelope({ accepted: true }); // lacking bot_id
      },
    });

    const user = userEvent.setup();
    renderRoute("/");

    const input = screen.getByLabelText(/a good place to start/i);
    await user.type(input, validUrl);
    await user.click(screen.getByRole("button", { name: /continue/i }));
    expect(joinCalls).toBe(0);
    await user.click(screen.getByRole("button", { name: /join meeting/i }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        /check the earlier request/i
      );
    });

    const submitBtn = screen.getByRole("button", { name: /join meeting/i });
    expect(submitBtn).toBeDisabled();
    expect(joinCalls).toBe(1);

    // User explicitly acknowledges status check before another attempt is permitted
    await user.click(
      screen.getByRole("button", {
        name: /i checked the status · allow a new attempt/i,
      })
    );
    expect(submitBtn).toBeEnabled();

    // Second attempt receives accepted response lacking a bot_id -> also ambiguous!
    await user.click(submitBtn);
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        /without a usable bot id/i
      );
    });
    expect(submitBtn).toBeDisabled();
    expect(joinCalls).toBe(2);
  });

  it("opens an existing stored report with zero mutation requests", async () => {
    const mock = setupStrictMockApi();
    renderRoute(`/meetings/${TEST_BOT_ID}`);

    await waitFor(() => {
      expect(
        screen.getByRole("heading", {
          level: 1,
          name: /q1 multilingual alignment & delivery sync/i,
        })
      ).toBeInTheDocument();
    });

    expect(mock.mutationCalls()).toHaveLength(0);
  });

  it("does not poll default pending intelligence status and stops active polling on completion, failure, and unmount", async () => {
    const botId = "55555555-5555-4555-8555-555555555555";
    let statusCalls = 0;

    setupStrictMockApi({
      [`GET /meeting-intelligence/${botId}`]: () => {
        throw httpError(404, "Not generated yet");
      },
      [`GET /meeting-intelligence/${botId}/status`]: () => {
        statusCalls += 1;
        return envelope({
          bot_id: botId,
          status: "pending",
          updated_at: "2026-12-15T10:00:00Z",
          error: null,
        });
      },
      [`GET /meeting-rag/${botId}/index-status`]: () => {
        throw httpError(404, "Not indexed");
      },
    });

    vi.useFakeTimers();
    const view = renderRoute(`/meetings/${botId}`);

    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(statusCalls).toBe(1);

    // Advance 12s: unsubmitted default pending status must NOT trigger polling
    await act(async () => {
      await vi.advanceTimersByTimeAsync(12_000);
    });
    expect(statusCalls).toBe(1);
    view.unmount();

    // Now test active processing job polling stopping on failure and unmount
    vi.useRealTimers();
    let pollStep = 0;
    const activeBotId = "66666666-6666-4666-8666-666666666666";
    setupStrictMockApi({
      [`GET /meeting-intelligence/${activeBotId}`]: () => {
        throw httpError(409, "Intelligence report is processing");
      },
      [`GET /meeting-intelligence/${activeBotId}/status`]: () => {
        pollStep += 1;
        return envelope({
          bot_id: activeBotId,
          status: pollStep >= 2 ? "failed" : "processing",
          updated_at: "2026-12-15T10:00:00Z",
          error: pollStep >= 2 ? "Groq quota exceeded" : null,
        });
      },
      [`GET /meeting-rag/${activeBotId}/index-status`]: () => {
        throw httpError(404, "Not indexed");
      },
    });

    vi.useFakeTimers();
    const activeView = renderRoute(`/meetings/${activeBotId}`);

    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(pollStep).toBe(1);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(5_100);
    });
    expect(pollStep).toBe(2);
    expect(screen.getByText(/groq quota exceeded/i)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /retry intelligence/i })
    ).toBeInTheDocument();

    // Advancing timers further after failure must not poll again
    await act(async () => {
      await vi.advanceTimersByTimeAsync(15_000);
    });
    expect(pollStep).toBe(2);
    activeView.unmount();
  });

  it("clears polling timers on unmount before terminal completion", async () => {
    const activeBotId = "77777777-7777-4777-8777-777777777777";
    let pollCount = 0;
    setupStrictMockApi({
      [`GET /meeting-intelligence/${activeBotId}`]: () => {
        throw httpError(409, "Processing");
      },
      [`GET /meeting-intelligence/${activeBotId}/status`]: () => {
        pollCount += 1;
        return envelope({
          bot_id: activeBotId,
          status: "processing",
          updated_at: "2026-12-15T10:00:00Z",
          error: null,
        });
      },
      [`GET /meeting-rag/${activeBotId}/index-status`]: () => {
        throw httpError(404, "Not indexed");
      },
    });

    vi.useFakeTimers();
    const view = renderRoute(`/meetings/${activeBotId}`);
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(pollCount).toBe(1);

    view.unmount();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(20_000);
    });
    expect(pollCount).toBe(1);
  });

  it("displays missing metadata as visibly unspecified and handles long meeting titles", async () => {
    setupStrictMockApi();
    renderRoute(`/meetings/${MINIMAL_BOT_ID}`);

    await waitFor(() => {
      expect(
        screen.getByRole("heading", {
          level: 1,
          name: /VeryLongUnbreakableProjectSyncTitleForMultilingualVerification/i,
        })
      ).toBeInTheDocument();
    });

    expect(screen.getByText(/date unavailable/i)).toBeInTheDocument();
    expect(screen.getByText(/duration unavailable/i)).toBeInTheDocument();
    expect(screen.getByText(/platform unavailable/i)).toBeInTheDocument();
  });
});
