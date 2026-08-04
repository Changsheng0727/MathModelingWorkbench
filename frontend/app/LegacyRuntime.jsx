"use client";

import { useCallback, useEffect, useState } from "react";

import RuntimeRecoveryNotice from "./RuntimeRecoveryNotice";

const STARTUP_TIMEOUT_MS = 12000;
const RECONNECT_TIMEOUT_MS = 8000;

function runtimeIssue(error) {
  return {
    kind: "runtime",
    title: "工作台界面启动失败",
    detail: error?.message || "前端运行组件未能加载，请重试启动或重新加载应用。",
  };
}

function backendIssue(detail = "") {
  return {
    kind: "backend",
    title: "未连接到本地服务",
    detail: detail || "客户端可能仍在启动，或本地后端已经退出。已有项目文件不会受到影响。",
  };
}

function bootstrapLegacyRuntime() {
  if (window.__MMW_LEGACY_BOOTSTRAP_PROMISE__) {
    return window.__MMW_LEGACY_BOOTSTRAP_PROMISE__;
  }
  if (window.__MMW_LEGACY_BOOTSTRAPPED__) {
    return Promise.resolve();
  }

  window.__MMW_LEGACY_BOOTSTRAPPED__ = true;
  const bootstrapPromise = import("../src/legacy-app.js")
    .catch((error) => {
      window.__MMW_LEGACY_BOOTSTRAPPED__ = false;
      throw error;
    })
    .finally(() => {
      delete window.__MMW_LEGACY_BOOTSTRAP_PROMISE__;
    });
  window.__MMW_LEGACY_BOOTSTRAP_PROMISE__ = bootstrapPromise;
  return bootstrapPromise;
}

async function probeBackend() {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), RECONNECT_TIMEOUT_MS);
  try {
    const response = await fetch("/api/health", {
      cache: "no-store",
      signal: controller.signal,
    });
    if (!response.ok) {
      throw new Error(`本地服务返回 HTTP ${response.status}`);
    }
  } catch (error) {
    if (error?.name === "AbortError") {
      throw new Error("连接超时，本地服务尚未准备完成。");
    }
    throw error;
  } finally {
    window.clearTimeout(timeout);
  }
}

export default function LegacyRuntime() {
  const [issue, setIssue] = useState(null);
  const [reconnecting, setReconnecting] = useState(false);

  const retryConnection = useCallback(async () => {
    if (reconnecting) {
      return;
    }
    setReconnecting(true);
    try {
      if (issue?.kind === "runtime") {
        await bootstrapLegacyRuntime();
        setIssue(null);
        return;
      }

      await probeBackend();
      setIssue(null);
      window.location.reload();
    } catch (error) {
      console.error("MathModelingWorkbench recovery failed", error);
      setIssue(issue?.kind === "runtime" ? runtimeIssue(error) : backendIssue(error?.message));
    } finally {
      setReconnecting(false);
    }
  }, [issue?.kind, reconnecting]);

  useEffect(() => {
    let disposed = false;
    const health = document.querySelector("#health");

    const syncHealthState = () => {
      if (disposed || !health) {
        return;
      }
      if (health.dataset.status === "connected") {
        setIssue((current) => (current?.kind === "backend" ? null : current));
      } else if (health.dataset.status === "disconnected") {
        setIssue((current) => (current?.kind === "runtime" ? current : backendIssue()));
      }
    };

    const observer = health
      ? new MutationObserver(syncHealthState)
      : null;
    observer?.observe(health, {
      attributes: true,
      attributeFilter: ["data-status"],
      childList: true,
      characterData: true,
      subtree: true,
    });
    syncHealthState();

    const startupTimeout = window.setTimeout(() => {
      if (!disposed && health?.dataset.status === "checking") {
        setIssue((current) => (
          current?.kind === "runtime"
            ? current
            : backendIssue("启动时间超过预期。可以重新连接；如果客户端刚打开，请稍候再试。")
        ));
      }
    }, STARTUP_TIMEOUT_MS);

    bootstrapLegacyRuntime().catch((error) => {
      if (!disposed) {
        console.error("MathModelingWorkbench runtime failed to load", error);
        setIssue(runtimeIssue(error));
      }
    });

    return () => {
      disposed = true;
      observer?.disconnect();
      window.clearTimeout(startupTimeout);
    };
  }, []);

  const reloadApplication = useCallback(() => {
    window.location.reload();
  }, []);

  return (
    <RuntimeRecoveryNotice
      issue={issue}
      reconnecting={reconnecting}
      onReconnect={retryConnection}
      onReload={reloadApplication}
    />
  );
}
