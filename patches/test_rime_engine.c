// 验证 ibus-rime「设置」菜单补丁的测试桩：
// 1. 初始化 Rime 引擎并检查属性列表包含 deploy / sync / setup 且 setup 标签为「设置」
// 2. 触发 property_activate("setup")，确认通过 IBUS_RIME_SETUP_COMMAND 启动外部命令
#include <stdio.h>
#include <string.h>
#include <glib.h>
#include <glib/gstdio.h>
#include "rime_engine.c"

RimeApi *rime_api = NULL;

void ibus_rime_start(gboolean full_check) {}
void ibus_rime_stop() {}

int main(int argc, char **argv)
{
    const char *marker = argv[1];
    const char *setup_cmd = argv[2];
    char *userdir = g_dir_make_tmp("rime-engine-test-XXXXXX", NULL);

    rime_api = rime_get_api();
    RIME_STRUCT(RimeTraits, traits);
    traits.shared_data_dir = "/usr/share/rime-data";
    traits.user_data_dir = userdir;
    traits.distribution_name = "Rime";
    traits.distribution_code_name = "ibus-rime";
    traits.distribution_version = "1.6.0";
    traits.app_name = "rime.test";
    rime_api->setup(&traits);
    rime_api->initialize(&traits);

    IBusRimeEngine *engine = g_object_new(IBUS_TYPE_RIME_ENGINE, NULL);
    gboolean found_setup = FALSE;
    gboolean found_deploy = FALSE;
    gboolean found_sync = FALSE;

    for (int i = 0;; ++i) {
        IBusProperty *prop = ibus_prop_list_get(engine->props, i);
        if (!prop)
            break;
        const char *key = ibus_property_get_key(prop);
        IBusText *label = ibus_property_get_label(prop);
        printf("prop[%d] key=%s label=%s\n", i, key,
               label ? ibus_text_get_text(label) : "(null)");
        if (!strcmp(key, "setup")) {
            found_setup = TRUE;
            if (!label || strcmp(ibus_text_get_text(label), "设置")) {
                fprintf(stderr, "unexpected setup label\n");
                return 2;
            }
        }
        if (!strcmp(key, "deploy"))
            found_deploy = TRUE;
        if (!strcmp(key, "sync"))
            found_sync = TRUE;
    }
    if (!found_setup || !found_deploy || !found_sync) {
        fprintf(stderr, "missing properties: setup=%d deploy=%d sync=%d\n",
                found_setup, found_deploy, found_sync);
        return 3;
    }

    g_setenv("IBUS_RIME_SETUP_COMMAND", setup_cmd, TRUE);
    IBusEngineClass *klass = IBUS_ENGINE_GET_CLASS(engine);
    if (!klass->property_activate) {
        fprintf(stderr, "no property_activate\n");
        return 4;
    }
    klass->property_activate(IBUS_ENGINE(engine), "setup", 0);
    g_usleep(300000);
    if (!g_file_test(marker, G_FILE_TEST_EXISTS)) {
        fprintf(stderr, "marker not created\n");
        return 5;
    }

    g_object_unref(engine);
    rime_api->finalize();
    return 0;
}
