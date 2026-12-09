import * as React from "react";
import * as TabsPrimitive from "@radix-ui/react-tabs";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/** .tabs / .tab — Radix handles arrows, Home and End. */
export const Tabs = TabsPrimitive.Root;

export const tabsListVariants = cva("flex gap-0.5 overflow-x-auto min-w-0", {
  variants: { bare: { false: "border-b border-border", true: "border-b-0" } },
  defaultVariants: { bare: false },
});

export function TabsList({ className, bare, ...props }: React.ComponentProps<typeof TabsPrimitive.List> & VariantProps<typeof tabsListVariants>) {
  return <TabsPrimitive.List className={cn(tabsListVariants({ bare }), className)} {...props} />;
}

export function TabsTrigger({ className, ...props }: React.ComponentProps<typeof TabsPrimitive.Trigger>) {
  return (
    <TabsPrimitive.Trigger
      className={cn(
        "-mb-px px-2.5 py-1.75 border-0 border-b-2 border-transparent bg-transparent text-text-2 font-sans font-medium text-ui leading-normal whitespace-nowrap cursor-pointer hover:text-text focus-visible:-outline-offset-2 aria-disabled:opacity-55 aria-disabled:cursor-not-allowed data-[state=active]:text-text data-[state=active]:border-accent max-md:min-h-11",
        className,
      )}
      {...props}
    />
  );
}

export function TabsContent({ className, ...props }: React.ComponentProps<typeof TabsPrimitive.Content>) {
  return <TabsPrimitive.Content className={cn("focus-visible:-outline-offset-2", className)} {...props} />;
}
