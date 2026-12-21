import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { renderRoute, setupStrictMockApi, TEST_BOT_ID } from "./mockApi";

describe("Ask Z-Meet redesigned workspace", () => {
  it("shows its source context and prefills a question without generating an answer", async () => {
    const mock = setupStrictMockApi();
    const user = userEvent.setup();
    renderRoute("/assistant");
    expect(screen.getByRole("heading", { name: /every meeting.*a clearer answer/i })).toBeInTheDocument();
    expect(screen.getByText("Your sources")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /browse meetings/i })).toHaveAttribute("href", "/meetings");
    await user.click(screen.getByRole("button", { name: /what requirements were discussed/i }));
    expect(screen.getByLabelText(/ask a question about your meetings/i)).toHaveValue("What requirements were discussed?");
    expect(screen.getByLabelText(/ask a question about your meetings/i)).toHaveFocus();
    expect(mock.mutationCalls()).toHaveLength(0);
  });

  it("resets advanced filters without clearing the selected meeting or calling the API", async () => {
    const mock = setupStrictMockApi();
    const user = userEvent.setup();
    renderRoute(`/assistant?meeting=${TEST_BOT_ID}`);
    await waitFor(() => expect(screen.getByLabelText("Meeting scope")).toHaveValue(TEST_BOT_ID));
    await user.click(screen.getByText("Filters"));
    expect(screen.getByText("Refine your sources")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Speaker"), "Speaker 2");
    await user.selectOptions(screen.getByLabelText("Source type"), "requirement");
    await user.click(screen.getByRole("button", { name: /reset filters/i }));
    expect(screen.getByLabelText("Speaker")).toHaveValue("");
    expect(screen.getByLabelText("Source type")).toHaveValue("");
    expect(screen.getByLabelText("Meeting scope")).toHaveValue(TEST_BOT_ID);
    await user.keyboard("{Escape}");
    expect(screen.getByText("Filters")).toHaveFocus();
    expect(mock.mutationCalls()).toHaveLength(0);
  });
});
