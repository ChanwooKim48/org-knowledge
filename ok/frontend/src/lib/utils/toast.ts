import { toast } from "sonner";

/**
 * Toast helper functions with OK brand colors and durations.
 * Success: teal (#009CA5), 3s
 * Correction: orange (#FA6600), 3s
 * Info: navy (#21364E), 3s
 * Warning: amber (#F8B62B), 3s
 * Error: red (#DA1720), 5s
 */

export function toastSuccess(message: string) {
  toast.success(message, {
    duration: 3000,
    style: { borderLeft: "4px solid #009CA5" },
  });
}

export function toastCorrection(message: string) {
  toast(message, {
    duration: 3000,
    icon: "✎",
    style: { borderLeft: "4px solid #FA6600" },
  });
}

export function toastInfo(message: string) {
  toast(message, {
    duration: 3000,
    style: { borderLeft: "4px solid #21364E" },
  });
}

export function toastWarning(message: string) {
  toast.warning(message, {
    duration: 3000,
    style: { borderLeft: "4px solid #F8B62B" },
  });
}

export function toastError(message: string) {
  toast.error(message, {
    duration: 5000,
    style: { borderLeft: "4px solid #DA1720" },
  });
}
