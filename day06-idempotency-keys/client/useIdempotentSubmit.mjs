// Vue 3 composable: one idempotency key per transfer the user MEANT to make.
// The key lives in state, not inside the click handler, so every retry reuses it.
import { ref, watch } from 'vue';

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// fn(key) sends the request and returns a fetch Response (or throws on a network error).
// input is the form data (a ref, reactive object or getter). Changing it means a new transfer.
export function useIdempotentSubmit(fn, { input, retries = 3, baseDelayMs = 300, sleep = wait } = {}) {
  const key = ref(null);
  const loading = ref(false);
  const error = ref(null);
  let inFlight = null;

  // The user edited the form: this is a different transfer, so it needs a new key
  if (input) watch(input, () => { key.value = null; }, { deep: true, flush: 'sync' });

  async function run() {
    if (!key.value) key.value = crypto.randomUUID();
    const myKey = key.value; // retries below always send this same key
    error.value = null;

    for (let attempt = 0; ; attempt += 1) {
      let res = null;
      try {
        res = await fn(myKey);
      } catch (err) {
        error.value = err; // network error: the transfer MAY have happened, so retry with the same key
      }
      const retryable = res === null || res.status === 409;
      if (!retryable) {
        // Success: the next transfer gets a fresh key. Any other answer is final for this key.
        if (res.ok && key.value === myKey) key.value = null;
        return res;
      }
      if (attempt >= retries) return res; // gave up, but KEEP the key so the next tap reuses it
      await sleep(baseDelayMs * 2 ** attempt); // 300 ms, 600 ms, 1200 ms
    }
  }

  // A second tap while one is running joins it instead of sending another request
  function submit() {
    if (!inFlight) {
      loading.value = true;
      inFlight = run().finally(() => {
        loading.value = false;
        inFlight = null;
      });
    }
    return inFlight;
  }

  return { submit, key, loading, error };
}
