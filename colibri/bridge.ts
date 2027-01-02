// Colibri for Phi: the official SDK behind a JSON-lines pipe.
//
// Phi's Python process starts this and talks to it over stdio. Each stdout line
// is one JSON object: an event (`message`, `ready`, `closed`) or the `result` of
// a command Phi wrote to stdin. Nothing here decides anything: every message in
// a watched Space goes up as it arrives, and writes happen only when Phi asks.
// Logs go to stderr so stdout stays the protocol.

import { createInterface } from "node:readline";
import { ColibriClient, type Message } from "@colibri-social/sdk";
import type { MessageInput } from "@colibri-social/sdk/client";

type Facet = NonNullable<Exclude<MessageInput, string>["facets"]>[number];
import { colibri } from "@colibri-social/lib";
import { FileStore } from "@colibri-social/sdk/file-store";

const log = (...args: unknown[]) => process.stderr.write(`${args.join(" ")}\n`);
for (const level of ["log", "info", "debug", "warn", "error"] as const) {
	console[level] = log;
}

type Command = {
	req: string;
	op: "send" | "react" | "history" | "join" | "preview" | "spaces" | "channels";
	space?: string;
	channel?: string;
	text?: string;
	reply_to?: string;
	facets?: Facet[];
	message?: string;
	emoji?: string;
	limit?: number;
	invite?: string;
};

const MENTION = "social.colibri.beta.richtext.facet#mention";
const REMEMBERED = 500;

const emit = (event: Record<string, unknown>) => {
	process.stdout.write(`${JSON.stringify(event)}\n`);
};

const identifier = process.env.COLIBRI_IDENTIFIER;
const password = process.env.COLIBRI_PASSWORD;
if (!identifier || !password) {
	log("COLIBRI_IDENTIFIER and COLIBRI_PASSWORD are required");
	process.exit(2);
}

// Messages Phi may answer or react to, newest last. Keyed by AT-URI.
const seen = new Map<string, Message>();
const remember = (message: Message) => {
	seen.delete(message.uri);
	seen.set(message.uri, message);
	if (seen.size > REMEMBERED) seen.delete(seen.keys().next().value as string);
};

type ParentView = { uri?: string; text?: string; author?: { did?: string } };

const shape = (message: Message) => {
	const mentions = (message.facets ?? []).flatMap((facet) =>
		facet.features
			.filter((f) => f.$type === MENTION && "did" in f)
			.map((f) => (f as { did: string }).did),
	);
	const parent = message.parent as ParentView | undefined;
	return {
		uri: message.uri,
		channel: message.channel.ref,
		channel_name: message.channel.name ?? "",
		author_did: message.author.did,
		author_handle: message.author.handle ?? "",
		author_name: message.author.displayName ?? "",
		author_is_bot: Boolean(message.author.isBot),
		text: message.text,
		mentions,
		attachments: (message.attachments ?? []).length,
		parent_uri: parent?.uri ?? "",
		parent_author_did: parent?.author?.did ?? "",
		parent_text: parent?.text ?? "",
		created_at: message.createdAt,
		caught_up: message.caughtUp,
	};
};

const client = await ColibriClient.login({
	identifier,
	password,
	store: new FileStore(process.env.COLIBRI_STATE ?? ".colibri-state.json"),
});

client.on("message", (message) => {
	remember(message);
	emit({ type: "message", ...shape(message) });
});
client.on("error", (error) => log("handler failed:", String(error)));

const run = async (cmd: Command): Promise<unknown> => {
	switch (cmd.op) {
		case "send": {
			if (!cmd.text) throw new Error("text is required");
			const input = { text: cmd.text, facets: cmd.facets };
			if (cmd.reply_to) {
				const parent = seen.get(cmd.reply_to);
				if (!parent) throw new Error("reply_to is not a message Phi has seen");
				const sent = await parent.reply(input);
				return { rkey: sent.rkey, channel: sent.channel.ref };
			}
			if (!cmd.channel) throw new Error("channel or reply_to is required");
			const sent = await client.channel(cmd.channel).send(input);
			return { rkey: sent.rkey, channel: sent.channel.ref };
		}
		case "react": {
			const target = cmd.message && seen.get(cmd.message);
			if (!target || !cmd.emoji) throw new Error("a seen message and an emoji are required");
			await target.react(cmd.emoji);
			return {};
		}
		case "history": {
			if (!cmd.channel) throw new Error("channel is required");
			const channel = client.channel(cmd.channel);
			await channel.fetch();
			const { messages } = await channel.messages({ limit: Math.min(cmd.limit ?? 30, 100) });
			for (const message of messages) remember(message);
			return { channel_name: channel.name ?? "", messages: messages.map(shape) };
		}
		case "join": {
			if (!cmd.invite) throw new Error("invite is required");
			const { space, status } = await client.join(cmd.invite);
			return { space: space.did, status };
		}
		case "preview": {
			if (!cmd.invite) throw new Error("invite is required");
			const { community, invitation } = await client.previewInvite(cmd.invite);
			return { community, invitation };
		}
		case "spaces": {
			const { communities } = await client.transport.query(colibri.actor.listCommunities.main);
			return communities.map((c) => ({ did: c.did, name: c.name }));
		}
		case "channels": {
			if (!cmd.space) throw new Error("space is required");
			const channels = await client.space(cmd.space).channels();
			return channels.map((c) => ({ ref: c.space, name: c.name }));
		}
	}
};

createInterface({ input: process.stdin }).on("line", async (line: string) => {
	let cmd: Command;
	try {
		cmd = JSON.parse(line);
	} catch {
		log("unreadable command");
		return;
	}
	try {
		emit({ type: "result", req: cmd.req, ok: true, data: await run(cmd) });
	} catch (error) {
		emit({ type: "result", req: cmd.req, ok: false, error: String(error) });
	}
});
process.stdin.on("end", () => {
	client.close();
	process.exit(0);
});

emit({ type: "ready", did: client.did });
