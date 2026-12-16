export function isNearBottom(
  el: { scrollTop: number; scrollHeight: number; clientHeight: number },
  threshold = 64,
): boolean {
  return el.scrollHeight - el.clientHeight - el.scrollTop <= threshold
}
