import Image from "next/image";

export default function BrandLogo({ className = "" }: { className?: string }) {
  return <Image
    src="/images/pororo_english_logo.png"
    alt="Pororo English"
    width={1200}
    height={280}
    priority
    className={`h-auto max-w-none ${className}`}
  />;
}
