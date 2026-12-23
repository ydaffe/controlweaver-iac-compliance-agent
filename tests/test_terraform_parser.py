from compliance_copilot.parsers import terraform

SAMPLE = """# storage
resource "aws_s3_bucket" "logs" {
  bucket = "my-logs"
  versioning {
    enabled = true
  }
}

data "aws_iam_policy_document" "p" {
  statement {
    actions = ["s3:*"]
  }
}
"""


def test_strips_parser_artifacts():
    bucket = terraform.parse("main.tf", SAMPLE)[0]
    assert bucket.body == {"bucket": "my-logs", "versioning": [{"enabled": True}]}
    assert bucket.address == "aws_s3_bucket.logs"


def test_records_the_line_of_each_block():
    assert [r.line for r in terraform.parse("main.tf", SAMPLE)] == [2, 9]


def test_data_blocks_are_prefixed():
    assert terraform.parse("main.tf", SAMPLE)[1].type == "data.aws_iam_policy_document"
