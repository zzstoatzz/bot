import { expect, test } from 'bun:test';
import { channels, linkedChannels, sourceNames } from '../../web/src/lib/discovery';

test('every discovery example can be followed in either direction', () => {
	for (const [index, item] of channels.entries()) {
		if (item.example === undefined) continue;
		expect(item.example).toBeGreaterThan(6);
		expect(channels[item.example]).toBeDefined();
		expect(linkedChannels(index)).toContain(item.example);
		expect(linkedChannels(item.example)).toContain(index);
	}
});

test('Semble is a visible source, a destination and a library binding', () => {
	const source = channels.findIndex((item) => item.name === 'Semble');
	expect(channels[source].binding).toBe('public_memory');
	expect(sourceNames.public_memory).toBe('Semble library');
	expect(linkedChannels(source).map((i) => channels[i].name)).toContain('Semble cards');
	expect(channels.filter((item) => item.type.includes('Dagster')).map((item) => item.name)).toEqual(
		['Nate’s likes'],
	);
});
