"use client";
import Image from "next/image";
import { useState } from "react";
import { cn } from "@/lib/utils";

/**
 * Photo from /public/images. If the file is not there yet it shows a soft gradient instead,
 * so the page never looks broken while you are still collecting photos.
 */
export function LandingImage({ src, alt, className, sizes = "(min-width: 1024px) 50vw, 100vw", priority = false, quality = 90 }: { src: string; alt: string; className?: string; sizes?: string; priority?: boolean; quality?: number }) {
  const [failed, setFailed] = useState(false);
  return (
    <div className={cn("relative overflow-hidden bg-gradient-to-br from-emerald-500/15 via-muted to-teal-500/15", className)}>
      {!failed && (
        <Image
          src={src}
          alt={alt}
          fill
          sizes={sizes}
          priority={priority}
          quality={quality}
          onError={() => setFailed(true)}
          className="object-cover transition duration-700 hover:scale-[1.03]"
        />
      )}
    </div>
  );
}