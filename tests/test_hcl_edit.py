from compliance_copilot.fixes.hcl_edit import add_block, set_attribute

TEXT = """# keep me
resource "aws_db_instance" "d" {
  name = "a{b" # brace in a string
  tags = {
    storage_encrypted = "a tag, not the setting"
  }
  storage_encrypted = false # todo
}
"""


def test_replaces_only_the_top_level_value():
    result = set_attribute(TEXT, "aws_db_instance.d", "storage_encrypted", "true")
    assert result == TEXT.replace("= false # todo", "= true # todo")


def test_adds_a_missing_attribute_inside_the_block():
    result = set_attribute(TEXT, "aws_db_instance.d", "multi_az", "true")
    assert result.endswith("  multi_az = true\n}\n")


def test_does_not_overwrite_expressions():
    text = TEXT.replace("= false", "= var.encrypt")
    assert set_attribute(text, "aws_db_instance.d", "storage_encrypted", "true") is None


def test_does_not_duplicate_blocks():
    once = add_block(TEXT, "aws_db_instance.d", "timeouts", 'create = "1h"')
    assert once is not None
    assert add_block(once, "aws_db_instance.d", "timeouts", 'create = "1h"') is None


def test_unknown_resource():
    assert set_attribute(TEXT, "aws_db_instance.zzz", "a", "1") is None
