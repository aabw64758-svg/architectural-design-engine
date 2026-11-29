function decimalParts(value: string) {
  const match = /^([+-]?)(\d+)(?:\.(\d*))?(?:e([+-]?\d+))?$/i.exec(value);
  if (!match) return null;
  const [, sign, integer, fraction = "", exponent = "0"] = match;
  return {
    units: BigInt(`${sign}${integer}${fraction}`),
    scale: fraction.length - Number(exponent),
  };
}

// The API serializes Decimal values as strings. Subtract before rounding or displaying.
export function difference(candidate: string, reference: string): string | null {
  const a = decimalParts(candidate);
  const b = decimalParts(reference);
  if (!a || !b) return null;
  const scale = Math.max(0, a.scale, b.scale);
  const result = a.units * 10n ** BigInt(scale - a.scale) - b.units * 10n ** BigInt(scale - b.scale);
  if (scale === 0) return String(result);
  const digits = String(result < 0n ? -result : result).padStart(scale + 1, "0");
  return `${result < 0n ? "-" : ""}${digits.slice(0, -scale)}.${digits.slice(-scale)}`;
}

export function formatMeasurement(value: string, fractionDigits: number, signed = false) {
  return new Intl.NumberFormat("ar", {
    maximumFractionDigits: fractionDigits, signDisplay: signed ? "exceptZero" : "auto",
  }).format(value as `${number}`);
}
