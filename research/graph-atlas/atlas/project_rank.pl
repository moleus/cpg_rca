use strict;
use warnings;
use List::Util qw(max);
use Time::HiRes qw(usleep);
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(production);

my ($folder,$prefix,$issue,$output,$scope) = @ARGV;
die "unknown option" if defined $scope && $scope ne '--intake';
die "expected projection folder, release prefix, issue and prediction path\n" unless defined $output;
die "unexpected issue" unless $issue =~ /^[A-Z0-9]+-\d+$/;
my (%base,%trace,%rows,%ids,%scores,%names);
my $pace = $ENV{ATLAS_PACE_MS} // 0;
die "invalid pace" unless $pace =~ /^\d+$/;
sub stream {
    my ($file,$fn) = @_;
    open my $from, '-|', 'gzip','-dc',$file or die "$file $!";
    while (<$from>) {
        usleep($pace*1000) if $pace && $. % 1000 == 0;
        chomp;
        $fn->($_);
    }
    close $from or die "broken stream $file";
}
stream("$prefix-features.tsv.gz",sub {
    return unless index($_[0], "$issue\tall\t") == 0;
    my ($name,$b) = (split /\t/,$_[0])[2,3];
    die $name if exists $base{$name} or !defined $b or $b < 0;
    $base{$name} = $b;
});
die "missing initialized scores" unless keys %base || defined $scope;
my ($digest,$declared);
stream("$folder/$issue.all.tsv.gz",sub {
    my ($line) = @_;
    if ($line =~ /^P\t0\t/) {
        my (undef,undef,$i,$parent,$how,$pt) = split /\t/,$line;
        die "path collision" if exists $trace{$i};
        $trace{$i} = [$parent,$how,$pt];
    } elsif ($line =~ /^R\t/) {
        my (undef,$id,$name,@m) = split /\t/,$line;
        die "bad method record" if exists $rows{$id} or @m < 23;
        $rows{$id} = \@m;
        push @{$ids{$name}},$id;
        $names{$id} = $name;
    } elsif ($line =~ /^S\tmethods\t(\d+)$/) { $declared = $1 }
    elsif ($line =~ /^D\t([a-f0-9]{64})$/) { $digest = $1 }
});
die "incomplete projection" unless $digest && $declared && keys %rows == $declared;
sub producer {
    my ($d,$i) = @_;
    return (0,0,0) unless $d > 0;
    my (@edges,@points);
    while ($i) {
        die "path gap" unless $trace{$i};
        my ($parent,$how,$point) = @{$trace{$i}};
        push @points,$point;
        push @edges,$how if $parent;
        die "cycle or wrong distance" if @edges > $d;
        $i = $parent;
    }
    die "distance mismatch" unless @edges == $d;
    my $route = join(' ',@edges);
    my $stored = $route =~ /\bstore load\b/ ? 1 : 0;
    my $supplied = $stored && $route =~ /^argument\b.*\bstore load\b/ ? 1 : 0;
    my $constant = $supplied && $points[0] =~ m{/(?:literal/|read/[A-Z][A-Z_0-9]*$)} ? 1 : 0;
    return ($stored,$supplied,$constant);
}
my @columns = qw(initialized distance stored supplied constant combined);
my ($added,$unmatched,$ambiguous,$state,$arg,$literal) = (0) x 6;
for my $name (sort keys %base) {
    next if exists $ids{$name};
    my $id = 'u'.(++$unmatched);
    $names{$id} = $name;
    $ids{$name} = [$id];
}
my $out;
if ($output ne '-') {
    open $out,'>',$output or die $!;
    print $out join("\t",qw(issue id method prior production role values receiver store argument literal),@columns),"\n";
}
my $processed = 0;
for my $id (sort keys %names) {
    usleep($pace*1000) if $pace && ++$processed % 1000 == 0;
    my $name = $names{$id};
    my $prior = exists $base{$name};
    my $original = $base{$name} // 0;
    my ($path) = $name =~ /^(.*):\d+-\d+ /;
    die $name unless defined $path;
    my $prod = production($path,$ENV{ATLAS_INTAKE}) ? 1 : 0;
    my $m = $rows{$id} // [(0) x 7,-1,0,-1,0];
    my ($role,$d,$w,$rd) = @$m[6,7,8,9];
    my ($store,$supply,$constant) = producer($d,$w);
    my $origin = $prod && !$role;
    my $evidence = $origin && $store;
    my $writer = $origin && $supply;
    my $fixed = $origin && $constant;
    my $simple = $rd > 0 ? 0.32/(3+$rd) : 0;
    ++$added unless $prior;
    ++$ambiguous if @{$ids{$name}} > 1;
    $state += $evidence;
    $arg += $writer;
    $literal += $fixed;
    my @rank = ($original,$original+$simple,$original+0.20*$evidence,$original+0.25*$writer,
                $original+0.30*$fixed,$original+0.04*$evidence+0.08*$writer+0.18*$fixed);
    $scores{$id} = \@rank;
    next unless $out;
    print $out join("\t",$issue,$id,$name,0+$prior,$prod,$role,$d,$rd,$store,$supply,$constant,
                   map { sprintf("%.17g",$_) } @rank),"\n";
}
if ($out) { close $out or die $! }
my %gold;
stream("$prefix-targets.tsv.gz",sub {
    my ($k,$name) = split /\t/,$_[0];
    $gold{$name} = 1 if $k eq $issue;
});
die "no evaluation targets" unless keys %gold || defined $scope;
my @found = map { $ids{$_}[0] } grep { exists $ids{$_} && @{$ids{$_}} == 1 } keys %gold;
my @ranks;
for my $i (0..$#columns) {
    my $best = max(map { $scores{$_}[$i] } @found);
    push @ranks, defined $best ? scalar(grep { $_->[$i] >= $best } values %scores) : 0;
}
print join(',',qw(issue digest methods prior added unmatched ambiguous pool gold mapped store argument literal),@columns),"\n";
print join(',', $issue,$digest,$declared,scalar(keys %base),$added,$unmatched,$ambiguous,scalar(keys %scores),
           scalar(keys %gold),scalar(@found),$state,$arg,$literal,@ranks),"\n";
