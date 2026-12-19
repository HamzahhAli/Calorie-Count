import { useEffect, useState } from "react";
import { api } from "../api";
import { foodEmoji, foodInitial } from "../foodVisuals";

// One request per barcode per page load, shared by every thumbnail.
const imageRequests = new Map<string, Promise<string | null>>();

function imageFor(gtin: string): Promise<string | null> {
  let request = imageRequests.get(gtin);
  if (!request) {
    request = api
      .lookupImage(gtin)
      .then((body) => body.image_url)
      .catch(() => null);
    imageRequests.set(gtin, request);
  }
  return request;
}

interface Props {
  name: string;
  gtin?: string;
}

/** Product photo for branded foods when Open Food Facts has one, else an emoji or initial. */
export default function FoodThumb({ name, gtin }: Props) {
  const [src, setSrc] = useState<string | null>(null);
  const [broken, setBroken] = useState(false);

  useEffect(() => {
    setSrc(null);
    setBroken(false);
    if (!gtin) return;
    let live = true;
    imageFor(gtin).then((url) => live && setSrc(url));
    return () => {
      live = false;
    };
  }, [gtin]);

  if (src && !broken) {
    return (
      <span className="thumb photo">
        <img src={src} alt="" loading="lazy" referrerPolicy="no-referrer" onError={() => setBroken(true)} />
      </span>
    );
  }
  const emoji = foodEmoji(name);
  return (
    <span className={emoji ? "thumb" : "thumb letter"} aria-hidden="true">
      {emoji ?? foodInitial(name)}
    </span>
  );
}
