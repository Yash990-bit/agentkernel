import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { parseSseBuffer } from "./api/client";
import { BudgetBar, ProvenanceBadge, RiskBadge, StatusBadge, TaintBadge } from "./components/Badges";
import { SettingsModal } from "./components/SettingsModal";
import { ApprovalsQueue } from "./pages/ApprovalsQueue";

describe("X2 UI Badges & XSS Safety", () => {
  it("renders status, taint, risk, provenance, and budget bars", () => {
    render(
      <div>
        <StatusBadge status="FAILED" />
        <TaintBadge tainted={true} />
        <RiskBadge risk="HIGH" />
        <ProvenanceBadge provenance="untrusted_external" />
        <BudgetBar label="Steps" used={15} max={30} />
      </div>
    );
    expect(screen.getByText("FAILED")).toBeInTheDocument();
    expect(screen.getByText("TAINTED")).toBeInTheDocument();
    expect(screen.getByText("HIGH")).toBeInTheDocument();
    expect(screen.getByText("untrusted_external")).toBeInTheDocument();
    expect(screen.getByText("15 / 30")).toBeInTheDocument();
  });

  it("renders untrusted script payload as escaped text", () => {
    const { container } = render(<pre>{"<script>alert(1)</script>"}</pre>);
    expect(container.querySelector("script")).toBeNull();
    expect(screen.getByText("<script>alert(1)</script>")).toBeInTheDocument();
  });
});

describe("SSE Buffer Parser", () => {
  it("parses split chunks, ignores heartbeats, and extracts id + data", () => {
    const chunk1 = ": heartbeat\n\nid: 4\ndata: {\"type\":\"step\",";
    const r1 = parseSseBuffer(chunk1);
    expect(r1.frames).toHaveLength(0);

    const chunk2 = r1.rest + '"status":"OK"}\n\n';
    const r2 = parseSseBuffer(chunk2);
    expect(r2.frames).toHaveLength(1);
    expect(r2.frames[0].id).toBe("4");
    expect(r2.frames[0].data?.status).toBe("OK");
  });
});

describe("SettingsModal", () => {
  it("rejects javascript: URLs and stores valid config in sessionStorage", () => {
    const onClose = vi.fn();
    render(<SettingsModal onClose={onClose} />);
    const input = screen.getByPlaceholderText("http://localhost:8000");
    fireEvent.change(input, { target: { value: "javascript:alert(1)" } });
    fireEvent.click(screen.getByText("Save"));
    expect(screen.getByText(/http: or https:/i)).toBeInTheDocument();
    expect(onClose).not.toHaveBeenCalled();

    fireEvent.change(input, { target: { value: "http://localhost:8000/" } });
    fireEvent.click(screen.getByText("Save"));
    expect(sessionStorage.getItem("x2_api_base_url")).toBe("http://localhost:8000");
    expect(onClose).toHaveBeenCalled();
  });
});

describe("ApprovalsQueue", () => {
  it("handles 409 Conflict gracefully", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce({
          ok: true,
          json: async () => ({
            approvals: [
              {
                id: "app-1",
                run_id: "run-1",
                tool_name: "file_delete",
                risk_level: "HIGH",
                status: "PENDING",
                validated_args: { path: "a.txt" },
              },
            ],
          }),
        })
        .mockResolvedValueOnce({
          ok: false,
          status: 409,
          text: async () => "Already decided",
        })
        .mockResolvedValueOnce({
          ok: true,
          json: async () => ({ approvals: [] }),
        })
    );

    render(
      <MemoryRouter>
        <ApprovalsQueue />
      </MemoryRouter>
    );
    const btn = await screen.findByText("Approve");
    fireEvent.click(btn);
    await waitFor(() => {
      expect(screen.getByText(/already decided or expired/i)).toBeInTheDocument();
    });
    vi.unstubAllGlobals();
  });
});
