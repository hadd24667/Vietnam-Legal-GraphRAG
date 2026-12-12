import type { PhrasingContent, Root } from "mdast";
import { toString } from "mdast-util-to-string";
import { SKIP, visit } from "unist-util-visit";

const citationMarkers = /\[(\d+)\]/g;

function citationNode(id: string): PhrasingContent {
  return {
    type: "link",
    url: "#can-cu",
    data: { hProperties: { dataCitationId: id } },
    children: [{ type: "text", value: `[${id}]` }],
  };
}

export function remarkLegalAnswer() {
  return (tree: Root) => {
    const start = tree.children.findIndex(
      (node) => node.type === "heading" && /^kết luận\s*[:.]?$/iu.test(toString(node).trim().normalize("NFC")),
    );
    const heading = tree.children[start];
    if (heading?.type === "heading") {
      heading.data = { hProperties: { className: ["conclusion-heading"] } };
      if (start > 0) {
        const end = tree.children.findIndex(
          (node, index) => index > start && node.type === "heading" && node.depth <= heading.depth,
        );
        const conclusion = tree.children.splice(start, (end < 0 ? tree.children.length : end) - start);
        tree.children.unshift(...conclusion);
      }
    }

    visit(tree, (node, index, parent) => {
      if (node.type === "link" || node.type === "linkReference") {
        const marker = toString(node).match(/^\[?(\d+)\]?$/);
        if (marker && parent && index !== undefined) {
          const children = parent.children as PhrasingContent[];
          children.splice(index, 1, citationNode(marker[1]));
        }
        return SKIP;
      }
      if (node.type !== "text" || index === undefined || !parent) return;
      const matches = [...node.value.matchAll(citationMarkers)];
      if (!matches.length) return;

      const children = parent.children as PhrasingContent[];
      const marked: PhrasingContent[] = [];
      let offset = 0;
      for (const match of matches) {
        if (match.index > offset) marked.push({ type: "text", value: node.value.slice(offset, match.index) });
        marked.push(citationNode(match[1]));
        offset = match.index + match[0].length;
      }
      if (offset < node.value.length) marked.push({ type: "text", value: node.value.slice(offset) });
      children.splice(index, 1, ...marked);
      return [SKIP, index + marked.length];
    });
  };
}
