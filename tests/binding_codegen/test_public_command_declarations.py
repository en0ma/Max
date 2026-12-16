import tempfile
import unittest
from pathlib import Path
import zipfile
from binding_codegen.public_command_declarations import discover,render

class PublicCommandDeclarationsTests(unittest.TestCase):
    def test_only_unambiguous_explicit_public_registry_declarations(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"sdk.zip"
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("volume.framework/source/maxon/commands.h", '''
namespace CommandClasses {
MAXON_DECLARATION(CommandClasses::EntryType, FIRST, "net.maxon.command.first");
// MAXON_DECLARATION(CommandClasses::EntryType, COMMENT, "net.maxon.command.comment");
MAXON_DECLARATION(CommandClasses::EntryType, PRIVATE, "net.maxon.private.hidden");
MAXON_DECLARATION(CommandClasses::EntryType, AMBIGUOUS, "net.maxon.command.one");
MAXON_DECLARATION(CommandClasses::EntryType, AMBIGUOUS, "net.maxon.command.two");
MAXON_DECLARATION(CommandClasses::EntryType, FLAGS, "net.maxon.command.flags", EXTRA);
}
MAXON_COMPONENT_OBJECT_REGISTER(Implementation, CommandClasses, "net.maxon.command.runtimeonly");
const char* fake=R"xx(namespace CommandClasses {
MAXON_DECLARATION(CommandClasses::EntryType, FAKE, "net.maxon.command.fake");
})xx";
''')
                z.writestr("volume.framework/source/private/hidden.h", '''
namespace CommandClasses {
MAXON_DECLARATION(CommandClasses::EntryType, HIDDEN, "net.maxon.command.hidden");
}
''')
            rows=discover(path)
            self.assertEqual(rows,[("FIRST","net.maxon.command.first")])
            self.assertIn('{"FIRST","net.maxon.command.first"}',render(rows))
