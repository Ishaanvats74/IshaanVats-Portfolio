/** Spinning circular seal (reference: sanidhyavats.me "rotating-stamp"). 炎 = flame. */
export function RotatingStamp({ text }: { text: string }) {
  return (
    <div className="rotating-stamp" aria-hidden="true">
      <svg viewBox="0 0 200 200">
        <defs><path id="stamp-circle" d="M100 100m-78 0a78 78 0 1 1 156 0a78 78 0 1 1-156 0" /></defs>
        <text><textPath href="#stamp-circle">{text}</textPath></text>
      </svg>
      <span lang="ja">炎</span>
    </div>
  )
}
