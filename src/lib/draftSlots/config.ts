// Server-only env reading for the draft slot feature. Never import from client components.
export interface DraftSlotsConfig {
  password: string | null;
  secret: string | null;
  token: string | null;
  repo: string;
  branch: string;
  /** Commissioner login can work (password and signing secret both set). */
  authConfigured: boolean;
  /** Picks can be stored and read live from GitHub (token set). */
  storageConfigured: boolean;
}

export const DEFAULT_REPO = "steg0139/fantasy-hof";
export const DEFAULT_BRANCH = "main";
export const DRAFT_SELECTIONS_PATH = "src/data/draft_selections.json";

const clean = (v: string | undefined): string | null => {
  const t = v?.trim();
  return t ? t : null;
};

export function getConfig(env: Record<string, string | undefined> = process.env): DraftSlotsConfig {
  const password = clean(env.COMMISSIONER_PASSWORD);
  const secret = clean(env.SESSION_SECRET);
  const token = clean(env.GITHUB_CONTENTS_TOKEN);
  return {
    password,
    secret,
    token,
    repo: clean(env.GITHUB_REPO) ?? DEFAULT_REPO,
    branch: clean(env.GITHUB_BRANCH) ?? DEFAULT_BRANCH,
    authConfigured: password !== null && secret !== null,
    storageConfigured: token !== null,
  };
}
