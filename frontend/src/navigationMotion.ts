import {flushSync} from 'react-dom';

/** Commit the approved route immediately. CSS animates only the new workspace. */
export function navigateHashSmoothly(hash: string, onCommit?: () => void) {
  if (location.hash === hash) {
    onCommit?.();
    return;
  }
  flushSync(() => {
    location.hash = hash;
    onCommit?.();
    window.dispatchEvent(new Event('pilotodin:route-commit'));
  });
}
