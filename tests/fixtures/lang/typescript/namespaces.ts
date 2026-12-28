// Namespaces and ambient declarations. Traps: a namespace names the container
// of its members but is not a symbol; ambient blocks are transparent.
export namespace Format {
  export interface Options {
    locale: string;
  }

  export function date(value: Date, options: Options): string {
    return value.toLocaleDateString(options.locale);
  }

  export namespace Money {
    export const cents = (amount: number): number => Math.round(amount * 100);
  }
}

declare global {
  interface Window {
    analytics: string;
  }
}

declare module '*.svg' {
  export function load(): string;
}

declare function legacyInit(selector: string): void;

export namespace Limits {
  export const upload = 10;
  const download = 20;
}

declare module '*.png' {
  const source: string;
  export default source;
}
