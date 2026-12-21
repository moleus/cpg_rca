package ApacheFields;
use strict;
use warnings;
use JSON::PP;
use Time::Local qw(timegm);
use Digest::SHA qw(sha256_hex);
use Exporter 'import';
use File::Basename qw(dirname);
our @EXPORT_OK = qw(load_json digest stamp log_lines production);
open my $legacy, '<', dirname(__FILE__).'/legacy-production.txt' or die $!;
my %frozen=map { chomp; $_ => 1 } <$legacy>;
close $legacy or die $!;

my $json = JSON::PP->new->ascii->allow_nonref;
sub load_json {
    my ($file) = @_;
    open my $in, '<:raw', $file or die "$file $!";
    local $/;
    return decode_json(<$in>);
}
sub digest {
    my ($f) = @_;
    my @parts = map { $json->encode($_) . ': ' . $json->encode($f->{$_}) } sort keys %$f;
    return sha256_hex('{' . join(', ', @parts) . '}');
}
sub stamp {
    my ($s) = @_;
    die "date $s" unless $s =~ /^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)(\.\d+)?([+-])(\d\d):?(\d\d)$/;
    my ($y,$mo,$d,$h,$m,$sec,$ms,$sign,$hh,$mm) = ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10);
    return timegm($sec,$m,$h,$d,$mo-1,$y)+($ms // 0)-($sign eq '+' ? 1 : -1)*($hh*3600+$mm*60);
}
sub log_lines {
    my ($desc) = @_;
    my @out;
    for (split /\R|\x1c|\x1d|\x1e/, $desc // '') {
        next if /\bat [\w.\$]+\([^()]*\.java:\d+\)/u;
        my $prefix = substr($_, 0, 180);
        next unless $prefix =~ /\b(?:TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL)\b/u;
        my ($a, $b) = ($-[0], $+[0]);
        push @out, substr($_, 0, 2000) if $prefix =~ /\b\d{1,2}:\d\d:\d\d\b/u or
            (substr($_,0,$a) !~ /[^ \[\]\t]/ and substr($_,$b) =~ /^\s*[:\-\]]/u);
    }
    return @out;
}
sub production {
    my ($p,$wave) = @_;
    return 0 if defined $wave && !$frozen{$wave} && "/$p" =~ m{/src/it/};
    return 0 if defined $wave && !$frozen{$wave} && $wave ne 'thirteenth' && "/$p" =~ m{/tck\d*/src/java/};
    return $p =~ /\.java$/ && "/$p" !~ m{/(?:tests?|itests?|test[^/]*-sources|examples?|benchmarks?|src/test[^/]*|test-classes|testutils|testkit|generated[^/]*)/|/(?:Test[A-Z]|ITCase)|(?:Tests?|ITCase|TestCase)\.java$} && $p !~ m{/(?:package-info|module-info)\.java$};
}

1;
