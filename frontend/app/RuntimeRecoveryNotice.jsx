"use client";

export default function RuntimeRecoveryNotice({ issue, reconnecting, onReconnect, onReload }) {
  if (!issue) {
    return null;
  }

  return (
    <div className="runtime-recovery" role="alert" aria-live="assertive" aria-atomic="true">
      <div className="runtime-recovery-mark" aria-hidden="true">!</div>
      <div className="runtime-recovery-copy">
        <strong>{issue.title}</strong>
        <p>{reconnecting ? "正在检查本地服务，请稍候。" : issue.detail}</p>
      </div>
      <div className="runtime-recovery-actions" aria-label="连接恢复操作">
        <button
          className="primary compact"
          type="button"
          disabled={reconnecting}
          aria-busy={reconnecting ? "true" : "false"}
          onClick={onReconnect}
        >
          {reconnecting ? "正在连接" : "重新连接"}
        </button>
        <button className="ghost compact" type="button" disabled={reconnecting} onClick={onReload}>
          重新加载
        </button>
      </div>

      <style jsx>{`
        .runtime-recovery {
          position: fixed;
          z-index: 70;
          inset-block-start: 16px;
          inset-inline-start: 50%;
          display: flex;
          align-items: flex-start;
          gap: var(--space-3);
          width: min(720px, calc(100vw - 32px));
          padding: var(--space-4);
          border: 1px solid var(--red);
          border-radius: 8px;
          background: var(--panel);
          color: var(--text);
          box-shadow: var(--shadow-lg);
          transform: translateX(-50%);
        }

        .runtime-recovery-mark {
          display: grid;
          flex: 0 0 28px;
          width: 28px;
          height: 28px;
          place-items: center;
          border-radius: 50%;
          background: var(--red-soft);
          color: var(--red);
          font-weight: 800;
        }

        .runtime-recovery-copy {
          min-width: 0;
          flex: 1 1 auto;
          padding-block-start: 2px;
        }

        .runtime-recovery-copy strong {
          display: block;
          margin-block-end: var(--space-1);
          font-size: 15px;
        }

        .runtime-recovery-copy p {
          max-width: 65ch;
          color: var(--muted);
          line-height: 1.55;
          overflow-wrap: anywhere;
        }

        .runtime-recovery-actions {
          display: flex;
          flex: 0 0 auto;
          flex-wrap: wrap;
          gap: var(--space-2);
        }

        @media (max-width: 680px) {
          .runtime-recovery {
            flex-wrap: wrap;
          }

          .runtime-recovery-copy {
            flex-basis: calc(100% - 40px);
          }

          .runtime-recovery-actions {
            width: 100%;
            padding-inline-start: 40px;
          }
        }

        @media (forced-colors: active) {
          .runtime-recovery {
            border-width: 2px;
          }

          .runtime-recovery-mark {
            border: 1px solid CanvasText;
          }
        }
      `}</style>
    </div>
  );
}
