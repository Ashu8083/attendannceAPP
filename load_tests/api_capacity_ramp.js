import http from "k6/http";
import { check } from "k6";
import { SharedArray } from "k6/data";
import exec from "k6/execution";
import { Rate } from "k6/metrics";

const USERS_FILE = __ENV.USERS_FILE || "./test_users.json";
const BASE_URL = __ENV.BASE_URL || "http://100.116.57.13:8000";

const users = new SharedArray("load_users", () => JSON.parse(open(USERS_FILE)));
const apiErrorRate = new Rate("api_error_rate");

export const options = {
  scenarios: {
    api_capacity_ramp: {
      executor: "ramping-vus",
      startVUs: 10,
      stages: [
        { duration: "10s", target: 25 },
        { duration: "10s", target: 50 },
        { duration: "10s", target: 100 },
        { duration: "10s", target: 150 },
        { duration: "5s", target: 0 },
      ],
      gracefulRampDown: "5s",
    },
  },
  thresholds: {
    api_error_rate: ["rate<0.05"],
  },
};

export default function () {
  const idx = exec.scenario.iterationInTest % users.length;
  const user = users[idx];
  const res = http.get(
    `${BASE_URL}/employee/attendance/distance?employee_latitude=${user.lat}&employee_longitude=${user.lng}`,
    {
      headers: { Authorization: `Bearer ${user.token}` },
      tags: { endpoint: "distance", org: user.organisation_code },
      timeout: "30s",
    }
  );
  const ok = check(res, {
    "distance status 200": (r) => r.status === 200,
  });
  apiErrorRate.add(!ok);
}
