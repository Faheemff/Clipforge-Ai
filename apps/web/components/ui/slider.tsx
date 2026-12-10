"use client";

import * as SliderPrimitive from "@radix-ui/react-slider";
import { forwardRef, type ComponentPropsWithoutRef, type ElementRef } from "react";
import { cn } from "@/lib/utils";

type SliderProps = ComponentPropsWithoutRef<typeof SliderPrimitive.Root> & {
  thumbLabels?: string[];
};

export const Slider = forwardRef<ElementRef<typeof SliderPrimitive.Root>, SliderProps>(
  function Slider({ className, thumbLabels, ...props }, ref) {
    return (
      <SliderPrimitive.Root
        ref={ref}
        className={cn("relative flex w-full touch-none select-none items-center py-2", className)}
        {...props}
      >
        <SliderPrimitive.Track className="relative h-1.5 w-full grow overflow-hidden rounded-full bg-[color-mix(in_srgb,var(--foreground)_12%,transparent)]">
          <SliderPrimitive.Range className="absolute h-full bg-[var(--accent)]" />
        </SliderPrimitive.Track>
        {props.value?.map((value, index) => (
          <SliderPrimitive.Thumb
            key={`${value}-${index}`}
            className="block size-4 rounded-full border-2 border-[var(--accent-foreground)] bg-[var(--accent)] shadow outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)]"
            aria-label={thumbLabels?.[index]}
          />
        ))}
      </SliderPrimitive.Root>
    );
  },
);
