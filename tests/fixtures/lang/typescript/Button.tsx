// React wrappers. Traps: a component passed inline to forwardRef or memo is a
// function, but functions passed to any other call are callbacks; functions
// inside object-literal methods and class expressions are not symbols.
import * as React from 'react';
import { forwardRef, memo } from 'react';
import { z } from 'zod';

type ButtonProps = React.ComponentProps<'button'> & { size?: 'sm' | 'lg' };

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ size = 'sm', ...props }, ref) => <button ref={ref} data-size={size} {...props} />,
);

export const Avatar = memo(function Avatar({ url }: { url: string }): JSX.Element {
  return <img src={url} />;
});

export const Row = memo(
  forwardRef<HTMLDivElement, { label: string }>((props, ref) => <div ref={ref}>{props.label}</div>),
);

export const Badge = memo((props) => <span>{props.text}</span>);

export const MemoButton = memo(Button);

export const Port = z.preprocess((value) => Number(value), z.number());

export const registry = {
  create() {
    function report(message: string) {
      console.log(message);
    }
    return { report };
  },
};

export const Hidden = class {
  method() {}
};
