import { $, initChrome, fmt } from "./common.js";

const meta = await initChrome();
if (meta?.topic_anchor?.effective_topics) $("#anchor").textContent = fmt(meta.topic_anchor.effective_topics, 0);
