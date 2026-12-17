/**
 * Adapter contract check (type-only, no runtime).
 *
 * Proves that `createGuardsPlugin` produces hooks assignable to the real
 * `Hooks` type published by `@opencode-ai/plugin`. Kept out of the runtime
 * path so the plugin itself has zero dependencies; checked by CI with:
 *
 *   npm i -D typescript @opencode-ai/plugin
 *   npx tsc -p plugins/opencode/tsconfig.contract.json
 */
import type { Hooks } from "@opencode-ai/plugin";

import { createGuardsPlugin } from "./guards.ts";

const plugin = await createGuardsPlugin()({} as never);

const contract: Hooks = (await plugin) as Hooks;

export default contract;