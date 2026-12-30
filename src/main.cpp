#include "Settings.h"
#include "StoneSwap.h"

SKSE_PLUGIN_LOAD(const SKSE::LoadInterface* a_skse)
{
	SKSE::Init(a_skse);
	logs::info("Local Terrain v0.1.0 loading on Skyrim {}", a_skse->RuntimeVersion().string());

	Settings::Get().Load();
	if (!Settings::Get().enabled) {
		logs::info("disabled in LocalTerrain.ini");
		return true;
	}
	StoneSwap::Install();
	SKSE::GetMessagingInterface()->RegisterListener([](SKSE::MessagingInterface::Message* a_msg) {
		if (a_msg->type == SKSE::MessagingInterface::kDataLoaded) {
			StoneSwap::Init();
		}
	});
	return true;
}
