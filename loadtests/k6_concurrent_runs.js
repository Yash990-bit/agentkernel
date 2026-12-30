import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  vus: 10,
  iterations: 10,
  thresholds: {
    http_req_failed: ["rate==0"],
  },
};

const BASE_URL = __ENV.BASE_URL || "http://localhost:8000";
const API_KEY = __ENV.API_KEY || "dev-local-token";

export default function () {
  const headers = {
    Authorization: `Bearer ${API_KEY}`,
    "Content-Type": "application/json",
  };

  const createRes = http.post(
    `${BASE_URL}/api/v1/runs`,
    JSON.stringify({
      task: "Execute 30-step benchmark run",
      provider: "mock",
      model: "mock-agent-v1",
      step_budget: 30,
      token_budget: 60000,
      time_budget_sec: 180,
    }),
    { headers }
  );
  check(createRes, { "created 202": (r) => r.status === 202 });
  const runId = createRes.json("run_id");

  let status = "PENDING";
  for (let i = 0; i < 60; i++) {
    sleep(0.5);
    const getRes = http.get(`${BASE_URL}/api/v1/runs/${runId}`, { headers });
    check(getRes, { "status 200": (r) => r.status === 200 });
    status = getRes.json("status");
    if (status === "COMPLETED" || status === "FAILED" || status === "BUDGET_EXCEEDED") {
      break;
    }
  }
  check(status, { "completed": (s) => s === "COMPLETED" });
}
