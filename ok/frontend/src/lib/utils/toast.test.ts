import { describe, it, expect, vi, beforeEach } from "vitest";

const mockToast = vi.hoisted(() => {
  const fn = vi.fn();
  return Object.assign(fn, {
    success: vi.fn(),
    error: vi.fn(),
    warning: vi.fn(),
  });
});

vi.mock("sonner", () => ({
  toast: mockToast,
}));

import {
  toastSuccess,
  toastCorrection,
  toastInfo,
  toastWarning,
  toastError,
} from "./toast";

describe("toast helpers", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("toastSuccess calls toast.success with 3s duration and teal border", () => {
    toastSuccess("Item confirmed");
    expect(mockToast.success).toHaveBeenCalledWith("Item confirmed", {
      duration: 3000,
      style: { borderLeft: "4px solid #009CA5" },
    });
  });

  it("toastCorrection calls toast with 3s duration and orange border", () => {
    toastCorrection("Correction applied");
    expect(mockToast).toHaveBeenCalledWith("Correction applied", {
      duration: 3000,
      icon: "✎",
      style: { borderLeft: "4px solid #FA6600" },
    });
  });

  it("toastInfo calls toast with 3s duration and navy border", () => {
    toastInfo("Copied to clipboard");
    expect(mockToast).toHaveBeenCalledWith("Copied to clipboard", {
      duration: 3000,
      style: { borderLeft: "4px solid #21364E" },
    });
  });

  it("toastWarning calls toast.warning with 3s duration and amber border", () => {
    toastWarning("Limited sources");
    expect(mockToast.warning).toHaveBeenCalledWith("Limited sources", {
      duration: 3000,
      style: { borderLeft: "4px solid #F8B62B" },
    });
  });

  it("toastError calls toast.error with 5s duration and red border", () => {
    toastError("Connection failed");
    expect(mockToast.error).toHaveBeenCalledWith("Connection failed", {
      duration: 5000,
      style: { borderLeft: "4px solid #DA1720" },
    });
  });
});
