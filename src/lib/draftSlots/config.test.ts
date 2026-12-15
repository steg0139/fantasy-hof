import { describe, expect, it } from "vitest";
import { getConfig } from "./config";

describe("getConfig", () => {
  it("is unconfigured with no env", () => {
    const c = getConfig({});
    expect(c.authConfigured).toBe(false);
    expect(c.storageConfigured).toBe(false);
    expect(c.repo).toBe("steg0139/fantasy-hof");
    expect(c.branch).toBe("main");
  });
  it("needs both password and secret for auth", () => {
    expect(getConfig({ COMMISSIONER_PASSWORD: "p" }).authConfigured).toBe(false);
    expect(getConfig({ COMMISSIONER_PASSWORD: "p", SESSION_SECRET: "s" }).authConfigured).toBe(true);
  });
  it("treats blank values as unset and honours overrides", () => {
    const c = getConfig({ GITHUB_CONTENTS_TOKEN: "  ", GITHUB_REPO: "a/b", GITHUB_BRANCH: "dev" });
    expect(c.storageConfigured).toBe(false);
    expect(c.repo).toBe("a/b");
    expect(c.branch).toBe("dev");
  });
});
