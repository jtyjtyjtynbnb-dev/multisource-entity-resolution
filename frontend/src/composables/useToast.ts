import { readonly, ref } from "vue";

export type ToastTone = "info" | "error";

const message = ref("");
const tone = ref<ToastTone>("info");
const visible = ref(false);

let hideTimer: ReturnType<typeof setTimeout> | undefined;

export function useToast() {
  function showToast(text: string, nextTone: ToastTone = "info"): void {
    message.value = text;
    tone.value = nextTone;
    visible.value = true;
    if (hideTimer) clearTimeout(hideTimer);
    hideTimer = setTimeout(() => {
      visible.value = false;
    }, 3600);
  }

  return {
    message: readonly(message),
    tone: readonly(tone),
    visible: readonly(visible),
    showToast,
  };
}
