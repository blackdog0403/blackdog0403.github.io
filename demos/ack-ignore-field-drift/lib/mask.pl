#!/usr/bin/perl
# Masks account IDs, ARNs, resource IDs, IPs and credentials in stdin.
# Same input value -> same token within one run (MASK_SALT), so a time series
# still shows which IP came and went. The salt is never written to disk.
use strict;
use warnings;
$| = 1;
use Digest::SHA qw(sha256_hex);

my $salt = $ENV{MASK_SALT} // 'unsalted';
sub tok { my ($kind, $v) = @_; return "<$kind:" . substr(sha256_hex("$salt|$v"), 0, 6) . ">"; }

# Keeps the resource type and test-prefixed names; drops account and generated IDs.
sub arn {
    my ($svc, $res) = @_;
    my @parts = split m{/}, $res;
    if ($parts[0] eq 'assumed-role' && @parts > 2) { $#parts = 1; push @parts, '<session>'; }
    for (@parts) { $_ = '<id>' if /^[0-9a-f]{8,}$/ || /^[0-9A-Za-z]{16,}$/ && /\d/; }
    return "arn:$svc:<region>:<account>:" . join('/', @parts);
}

while (my $l = <STDIN>) {
    $l =~ s{arn:aws[a-z-]*:([a-z0-9-]+):[a-z0-9-]*:\d{0,12}:([A-Za-z0-9_+=,.@:/-]+)}{arn($1, $2)}ge;
    $l =~ s{\b[0-9A-F]{32}\.[a-z0-9]+\.([a-z0-9-]+)\.eks\.amazonaws\.com}{<eks-endpoint>.$1.eks.amazonaws.com}g;
    $l =~ s{\b(internal-)?([a-z0-9-]+)-\d{6,}\.([a-z0-9-]+)\.elb\.amazonaws\.com}{($1//'')."$2-<id>.$3.elb.amazonaws.com"}ge;
    $l =~ s{\b(AKIA|ASIA|AROA|AIDA|ANPA)[A-Z0-9]{12,}\b}{<$1-key>}g;
    $l =~ s{\b(sg|sgr|eni|vpc|subnet|i|igw|nat|rtb|eipalloc|eipassoc|vpce|lt|acl|ami|vol)-[0-9a-f]{8,17}\b}{tok($1, $&)}ge;
    $l =~ s{\bip-(\d{1,3})-(\d{1,3})-(\d{1,3})-(\d{1,3})\b}{"ip-" . tok('ip', "$1.$2.$3.$4")}ge;
    $l =~ s{\b(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})\b}{tok('ip', $1)}ge;
    $l =~ s{\b\d{12}\b}{<account>}g;
    print $l;
}
