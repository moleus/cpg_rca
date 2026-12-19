use strict;
use warnings;
use HTML::Entities qw(decode_entities);
use JSON::PP;

my ($input, $dest) = @ARGV;
die "expected Jira cache and output directory\n" unless -d $input && -d $dest;
my $json = JSON::PP->new->canonical->utf8;
sub read_json {
    open my $f, '<', shift or die $!;
    local $/;
    return $json->decode(<$f>);
}
my (%cases, %pins, %reports, %obs);
open my $f, '<', 'results/stages-study.csv' or die $!;
while (<$f>) {
    my ($k,$repo,$scope,$strict,$gold) = (split /,/)[0,1,2,5,9];
    next unless $repo eq 'flink' or $repo eq 'zookeeper';
    die $k if exists $cases{$k} or $strict !~ /^[01]$/ or $gold !~ /^\d+$/;
    $cases{$k} = [$repo, $scope, $strict, $gold];
}
die unless keys %cases == 271;
for my $repo (qw(zookeeper flink)) {
    open my $csv, '<', "results/$repo.csv" or die $!;
    while (<$csv>) {
        my ($k, $p, $fix, $n) = (split /,/)[0,1,2,9];
        next unless $cases{$k};
        die $k if exists $pins{$k} or $cases{$k}[0] ne $repo or $n != $cases{$k}[3];
        $pins{$k} = [$p, $fix];
    }
    open my $links, '<', "results/$repo-links.jsonl" or die $!;
    while (<$links>) {
        my $a = $json->decode($_);
        my $k = $a->{issue};
        die $k unless $cases{$k} and $cases{$k}[0] eq $repo and !exists $obs{$k};
        $obs{$k} = $a->{stack};
    }
}
for my $path (glob "$input/jira-all-*.json") {
    for my $r (@{read_json($path)->{issues}}) {
        my $k = $r->{key};
        next unless exists $cases{$k};
        die $k if exists $reports{$k};
        $reports{$k} = decode_entities($r->{fields}{description} // '');
    }
}
open my $pins, '>', "$dest/original-pairs.csv" or die $!;
open my $lines, '>', "$dest/original-lines.jsonl" or die $!;
print $pins "issue,repo,scope,strict,gold,off_root,parent,fix\n";
open my $v, '<', 'results/virtual-original.csv' or die $!;
my %off;
while (<$v>) {
    my ($k,$n) = (split /,/)[0,4];
    $off{$k} = $n if exists $cases{$k};
}
for my $k (sort { $cases{$b}[0] cmp $cases{$a}[0] || $a cmp $b } keys %cases) {
    die $k unless $pins{$k} && $obs{$k} && exists $reports{$k} && defined $off{$k};
    print $pins join(',', $k, @{$cases{$k}}, $off{$k}, @{$pins{$k}}), "\n";
    my %keep;
    my @stack = @{$obs{$k}};
    splice @stack, 10 if @stack > 10;
    while ($reports{$k} =~ /\bat (?:[\w.\$\@\/-]+\/)?([\w.\$]+)\.([\w\$<>]+)\(([\w\$]+)\.java:(\d+)\)/gu) {
        my ($class,$name,$file,$line) = ($1,$2,$3,0+$4);
        $name = (split /[.\$]/, $class)[-1] if $name eq '<init>';
        next unless grep { m{(?:^|/)\Q$file\E\.java:\d+-\d+ \Q$name\E\z} } @stack;
        $keep{join("\t",$file,$name,$line)} = 1;
    }
    print $lines $json->encode({issue=>$k,lines=>[sort keys %keep]}), "\n";
}
close $pins or die $!;
close $lines or die $!;
