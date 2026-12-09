import * as React from "react";
import * as SelectPrimitive from "@radix-ui/react-select";
import { cva, type VariantProps } from "class-variance-authority";
import { Check, ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";

export const Select = SelectPrimitive.Root;
export const SelectValue = SelectPrimitive.Value;
export const SelectGroup = SelectPrimitive.Group;

/** .select — same box as .input, chevron on the right. */
export const selectTriggerVariants = cva(
  "inline-flex items-center justify-between gap-1.5 min-w-0 h-7 pl-2 pr-1.5 border border-border-control rounded-ctl bg-surface text-text text-ui text-left cursor-pointer data-[placeholder]:text-text-3 max-md:min-h-11 [&>span]:truncate",
  {
    variants: { width: { full: "w-full", auto: "w-auto" } },
    defaultVariants: { width: "full" },
  },
);

export function SelectTrigger({
  className,
  width,
  children,
  ...props
}: React.ComponentProps<typeof SelectPrimitive.Trigger> & VariantProps<typeof selectTriggerVariants>) {
  return (
    <SelectPrimitive.Trigger className={cn(selectTriggerVariants({ width }), className)} {...props}>
      {children}
      <SelectPrimitive.Icon asChild>
        <ChevronDown aria-hidden className="size-3.5 shrink-0 text-text-2" />
      </SelectPrimitive.Icon>
    </SelectPrimitive.Trigger>
  );
}

export function SelectContent({
  className,
  children,
  position = "popper",
  ...props
}: React.ComponentProps<typeof SelectPrimitive.Content>) {
  return (
    <SelectPrimitive.Portal>
      <SelectPrimitive.Content
        position={position}
        sideOffset={4}
        className={cn(
          "z-50 min-w-(--radix-select-trigger-width) max-h-(--radix-select-content-available-height) overflow-hidden bg-surface text-text border border-border rounded-lg shadow-card",
          className,
        )}
        {...props}
      >
        <SelectPrimitive.Viewport className="p-1">{children}</SelectPrimitive.Viewport>
      </SelectPrimitive.Content>
    </SelectPrimitive.Portal>
  );
}

export function SelectItem({ className, children, ...props }: React.ComponentProps<typeof SelectPrimitive.Item>) {
  return (
    <SelectPrimitive.Item
      className={cn(
        "relative flex items-center gap-2 py-1.25 pl-6 pr-2 rounded-ctl text-ui cursor-pointer select-none outline-none data-[highlighted]:bg-accent-soft data-[highlighted]:text-accent-ink data-[state=checked]:text-accent-ink data-[disabled]:opacity-50 max-md:min-h-11",
        className,
      )}
      {...props}
    >
      <SelectPrimitive.ItemIndicator className="absolute left-1.5 inline-flex">
        <Check aria-hidden className="size-3.5" />
      </SelectPrimitive.ItemIndicator>
      <SelectPrimitive.ItemText>{children}</SelectPrimitive.ItemText>
    </SelectPrimitive.Item>
  );
}
