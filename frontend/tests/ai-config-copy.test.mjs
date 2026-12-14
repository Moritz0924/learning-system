import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { translate, translateModelTestFailure } from "../lib/i18n.mjs";


const nextConfigSource = new URL("../next.config.mjs", import.meta.url);
const configConsoleSource = new URL("../features/ai-config/ai-config-console.tsx", import.meta.url);


test("AI 配置中心为两种语言提供完整的可见文案", () => {
  assert.equal(translate("zh-CN", "config.title"), "AI 配置");
  assert.equal(translate("zh-CN", "config.modelProfiles"), "模型配置");
  assert.equal(translate("en-US", "config.title"), "AI configuration");
  assert.equal(translate("en-US", "config.modelProfiles"), "Model profiles");
});


test("开发模式不显示 Next.js 英文浮层", async () => {
  const source = await readFile(nextConfigSource, "utf8");

  assert.match(source, /devIndicators:\s*false/);
});


test("模型测试会按当前语言翻译安全的上游认证错误", () => {
  assert.equal(translateModelTestFailure("zh-CN", "model_test.provider_http_401"), "API 密钥无效、已失效或没有访问权限。");
  assert.equal(translateModelTestFailure("en-US", "model_test.provider_http_401"), "The API secret is invalid, expired, or lacks access.");
});

test("缺少已保存密钥时明确提示先保存，不误报服务商错误", () => {
  assert.equal(translateModelTestFailure("zh-CN", "runtime.credential_missing"), "无法读取已保存的 API 密钥，请先保存密钥后重试。");
  assert.equal(translateModelTestFailure("en-US", "runtime.credential_missing"), "The saved API secret could not be read. Save the secret before retrying.");
});

test("模型响应被截断时保留可操作的失败原因", () => {
  assert.equal(translateModelTestFailure("zh-CN", "model_test.provider_response_incomplete"), "模型回答被截断或为空，请重试。");
});


test("向量配置允许选择智谱 Embedding-3 的支持维度", async () => {
  const source = await readFile(configConsoleSource, "utf8");

  assert.match(source, /const embeddingDimensionOptions = \[256, 512, 1024, 1536, 2048\]/);
  assert.match(source, /e\.target\.value === "embedding" \? embeddingDimensionOptions\.at\(-1\) \?\? 2048 : null/);
});
