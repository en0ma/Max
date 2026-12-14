import unittest
from host.cinema4d.interactive_login import PromptFlow, assess_prompt_report, host_timeout_seconds, should_probe_existing_session, probe_existing_session, run_phases
from unittest.mock import patch
from pathlib import Path
from host.cinema4d.trial_lab import MARKERS

class InteractiveLoginTests(unittest.TestCase):
    def test_wait_for_actual_prompts(self):
        f=PromptFlow()
        self.assertIsNone(f.feed("Enter the license method:\r\n1. Maxon App\r\n2. Maxon Account\r\n"))
        self.assertEqual(f.feed("Please select: "),("menu","2"))
        f.sent("menu")
        self.assertIsNone(f.feed("Account email "))
        self.assertEqual(f.feed("address []: "),("email",None))
        f.sent("email")
        self.assertEqual(f.feed("Password: "),("password",None))
        f.sent("password")
        self.assertTrue(f.report["password_sent"])
        self.assertEqual(f.feed("Password: "),("stop",None))
    def test_unknown_menu_never_guesses(self):
        f=PromptFlow()
        self.assertIsNone(f.feed("1. Maxon App\r\nPlease select: "))
        self.assertTrue(f.report["menu_seen"])
        self.assertFalse(f.report["account_option_seen"])
    def test_denial_and_selection(self):
        for prompt in ("Authentication failed","Please choose one of the following options: "):
            f=PromptFlow()
            self.assertEqual(f.feed(prompt),("stop",None))
    def test_ansi_and_bracket_menu(self):
        f=PromptFlow()
        self.assertEqual(f.feed("\x1b[32m[4] Maxon Account\x1b[0m\r\nPlease select:"),("menu","4"))
    def test_repeated_menu_stops_without_another_submission(self):
        f=PromptFlow()
        self.assertEqual(f.feed("2. Maxon Account\nPlease select:"),("menu","2"))
        f.sent("menu")
        self.assertEqual(f.feed("Please select:"),("stop",None))
        self.assertEqual(f.feed("Email address:"),("stop",None))
        self.assertFalse(f.report["email_sent"])
    def test_repeated_email_stops_before_password(self):
        f=PromptFlow()
        self.assertEqual(f.feed("Email address:"),("email",None))
        f.sent("email")
        self.assertEqual(f.feed("Email address:"),("stop",None))
        self.assertEqual(f.feed("Password:"),("stop",None))
        self.assertFalse(f.report["password_sent"])
    def test_denial_is_terminal(self):
        f=PromptFlow()
        self.assertEqual(f.feed("Authentication failed"),("stop",None))
        self.assertTrue(f.report["denial_seen"])
        self.assertEqual(f.feed("Email address:"),("stop",None))
    def test_return_to_menu_after_password_is_terminal(self):
        f=PromptFlow()
        self.assertEqual(f.feed("Email address:"),("email",None))
        f.sent("email")
        self.assertEqual(f.feed("Password:"),("password",None))
        f.sent("password")
        self.assertEqual(f.feed("2. Maxon Account\nPlease select:"),("stop",None))
        self.assertTrue(f.report["password_sent"])
    def test_interactive_native_requires_real_report_and_all_markers(self):
        report={"evidence":"single_process_native_integration","baseline_verified":True,
                "plugin_found":True,"command_returned":True}
        tail="\n".join(MARKERS)
        self.assertTrue(assess_prompt_report("exited",0,report,tail,True)["native_sync_smoke_verified"])
        self.assertFalse(assess_prompt_report("exited",0,report,"",True)["native_sync_smoke_verified"])
        self.assertFalse(assess_prompt_report("timed_out",0,report,tail,True)["native_sync_smoke_verified"])
        self.assertFalse(assess_prompt_report("exited",1,report,tail,True)["native_sync_smoke_verified"])
        self.assertFalse(assess_prompt_report("exited",0,{"evidence":"fixture"},tail,True)["native_sync_smoke_verified"])
    def test_interactive_baseline_requires_successful_process(self):
        report={"evidence":"live_headless_host","cube_roundtrip":True}
        self.assertTrue(assess_prompt_report("exited",0,report,"",False)["baseline_verified"])
        self.assertFalse(assess_prompt_report("timed_out",0,report,"",False)["baseline_verified"])
    def test_live_timeout_default_and_overrides(self):
        self.assertEqual(host_timeout_seconds({}),1800)
        for value in (180,300,600,900,1800):
            self.assertEqual(host_timeout_seconds({"OMNI_HOST_TIMEOUT_SECONDS":str(value)}),value)
        for value in ("0","179","1801","invalid",""):
            with self.assertRaises(ValueError):
                host_timeout_seconds({"OMNI_HOST_TIMEOUT_SECONDS":value})
    def test_existing_session_only_after_clean_first_run_exit(self):
        first={"status":"exited","return_code":0,"password_sent":True,
               "config_restored":True,"report_present":False,"script_entered":False}
        self.assertTrue(should_probe_existing_session(first))
        for key,value in (("status","timed_out"),("return_code",1),("password_sent",False),
                          ("config_restored",False),("report_present",True),("script_entered",True),
                          ("denial_seen",True),("license_error",True),("license_selection_required",True),
                          ("unanswered_prompt_at_exit",True),("termination_failed",True)):
            self.assertFalse(should_probe_existing_session({**first,key:value}),key)
    def test_existing_session_does_not_send_credentials(self):
        data={"evidence":"live_headless_host","cube_roundtrip":True}
        diag={"status":"exited","return_code":0}
        with patch("host.cinema4d.interactive_login.run_host",return_value=(True,data,b"",diag)) as run:
            result=probe_existing_session(Path("c4dpy.exe"),Path("smoke.py"),{},Path("report.json"),90,native=False)
        self.assertTrue(result["baseline_verified"])
        self.assertTrue(run.call_args.kwargs["existing_license"])
        self.assertNotIn("account",run.call_args.kwargs)
        self.assertEqual(run.call_args.kwargs["timeout"],90)
    def test_stock_host_failure_blocks_native_launch(self):
        first={"status":"timed_out","return_code":None,"baseline_verified":False,"config_restored":True}
        report={}
        with patch("host.cinema4d.interactive_login.run_prompt",return_value=first) as login, patch("host.cinema4d.interactive_login.probe_existing_session") as follow:
            run_phases(Path("c4dpy.exe"),{"g_additionalModulePath":"unwanted"},("email","pw"),Path("."),600,Path("plugins"),report)
        self.assertFalse(report["stock_host_verified"])
        self.assertFalse(report["native_attempted"])
        self.assertEqual(login.call_args.args[1].name,"smoke.py")
        self.assertNotIn("g_additionalModulePath",login.call_args.args[2])
        follow.assert_not_called()
    def test_native_launched_only_after_stock_host_success(self):
        first={"status":"exited","return_code":0,"baseline_verified":True,"config_restored":True}
        report={}
        with patch("host.cinema4d.interactive_login.run_prompt",return_value=first), patch("host.cinema4d.interactive_login.probe_existing_session",return_value={"native_sync_smoke_verified":True}) as follow:
            run_phases(Path("c4dpy.exe"),{},("email","pw"),Path("."),600,Path("plugins"),report)
        self.assertTrue(report["stock_host_verified"])
        self.assertTrue(report["native_attempted"])
        self.assertTrue(report["native_sync_smoke_verified"])
        self.assertEqual(follow.call_args.args[1].name,"integration_smoke.py")
        self.assertEqual(follow.call_args.args[2]["g_additionalModulePath"],"plugins")
        self.assertTrue(follow.call_args.kwargs["native"])
if __name__=="__main__": unittest.main()
