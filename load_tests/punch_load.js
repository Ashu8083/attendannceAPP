import http from "k6/http";
import { check, sleep } from "k6";
import { SharedArray } from "k6/data";
import exec from "k6/execution";
import { Rate, Trend } from "k6/metrics";

const USERS_FILE = __ENV.USERS_FILE || "./test_users.json";
const FACE_FILE = __ENV.FACE_FILE || "./sample_face.jpg";
const BASE_URL = __ENV.BASE_URL || "http://100.116.57.13:8000";
const VUS = Number(__ENV.VUS || 20);
const THINK_SECONDS = Number(__ENV.THINK_SECONDS || 0.25);

const users = new SharedArray("load_users", () => JSON.parse(open(USERS_FILE)));
const faceBytes = open(FACE_FILE, "b");

const punchInDuration = new Trend("punch_in_duration_ms", true);
const punchOutDuration = new Trend("punch_out_duration_ms", true);
const punchErrorRate = new Rate("punch_error_rate");

export const options = {
  summaryTrendStats: ["avg", "min", "med", "p(50)", "p(90)", "p(95)", "p(99)", "max"],
  scenarios: {
    multi_org_punch_cycle: {
      executor: "shared-iterations",
      vus: VUS,
      iterations: users.length,
      maxDuration: "10m",
    },
  },
  thresholds: {
    punch_error_rate: ["rate<0.02"],
    punch_in_duration_ms: ["p(95)<5000"],
    punch_out_duration_ms: ["p(95)<5000"],
  },
};

export default function () {
  const user = users[exec.scenario.iterationInTest];
  const headers = { Authorization: `Bearer ${user.token}` };
  const query = `employee_latitude=${user.lat}&employee_longitude=${user.lng}`;
  const tags = { org: user.organisation_code };

  const inRes = http.post(
    `${BASE_URL}/employee/attendance/punch-in?${query}`,
    { face_image: http.file(faceBytes, "face.jpg", "image/jpeg") },
    { headers, tags: { ...tags, action: "punch_in" } }
  );
  punchInDuration.add(inRes.timings.duration);
  const inOk = check(inRes, {
    "punch-in returned 201": (r) => r.status === 201,
  });

  if (THINK_SECONDS > 0) {
    sleep(THINK_SECONDS);
  }

  const outRes = http.post(
    `${BASE_URL}/employee/attendance/punch-out?${query}`,
    { face_image: http.file(faceBytes, "face.jpg", "image/jpeg") },
    { headers, tags: { ...tags, action: "punch_out" } }
  );
  punchOutDuration.add(outRes.timings.duration);
  const outOk = check(outRes, {
    "punch-out returned 200": (r) => r.status === 200,
  });

  punchErrorRate.add(!(inOk && outOk));
}
