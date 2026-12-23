from compliance_copilot.parsers.variables import collect, is_unknown, resolve


def test_resolves_defaults_through_locals():
    variable = 'variable "open" {\n default = "0.0.0.0/0"\n}'
    values = collect([variable, "locals {\n cidr = var.open\n}"])
    assert resolve({"cidr_blocks": ["${local.cidr}"]}, values) == {"cidr_blocks": ["0.0.0.0/0"]}


def test_leaves_unset_variables_alone():
    values = collect(['variable "x" {\n type = string\n}'])
    assert is_unknown(resolve("${var.x}", values))


def test_circular_locals_terminate():
    values = collect(["locals {\n a = local.b\n b = local.a\n}"])
    assert is_unknown(resolve("${local.a}", values))
