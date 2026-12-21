use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(load_json log_lines digest);
use AtlasTables qw(rows index_by);
use Digest::SHA qw(sha1_hex);
use IPC::Open2;
use List::Util qw(max);
use ShortOwner qw(templates owners);

my $dir = shift or die "expected twelfth mirror root";
$ENV{GIT_NO_LAZY_FETCH} = $ENV{GIT_NO_REPLACE_OBJECTS} = 1;
my @git = ('git','-C',"$dir/maven-release.git");
my $pairs = index_by('results/twelfth-pairs.csv','issue');
my $trees = index_by('results/twelfth-census.csv','issue');
my $ref = index_by('whole/results/twelfth/all-audit.csv','issue');
my %use = map { $_->{issue} => 1 } grep { $_->{repo} eq 'maven-release' && $_->{label} ne 'unassessed' }
    rows('results/failed-cases.csv');
die 'cohort' unless keys %use == 5;
if (@ARGV && $ARGV[0] eq '--objects') {
    my %want;
    for my $k (sort keys %use) {
        my $tree = manifest($k);
        $want{$_} = 1 for values %$tree;
    }
    print "$_\n" for sort keys %want;
    exit;
}
die 'unexpected option' if @ARGV;
my (%logs,%methods,%labels);
for my $f (sort glob "$dir/jira/MRELEASE/*.json") {
    for my $r (@{load_json($f)->{issues}}) {
        my $k = $r->{key};
        next unless $use{$k};
        die $k if exists $logs{$k} || digest($r->{fields}) ne $pairs->{$k}{fields_sha256};
        $logs{$k} = [log_lines($r->{fields}{description})];
        die $k if @{$logs{$k}} != $pairs->{$k}{logs};
    }
}
my $root = 'whole/results/twelfth';
open my $in,'-|','xz','-dc',"$root/methods.tsv.xz" or die $!;
chomp(my $header = <$in>);
my @cols = split /\t/,$header;
while (<$in>) {
    next unless /^MRELEASE-\d+\t/;
    chomp;
    my %r;
    @r{@cols} = split /\t/,$_,-1;
    push @{$methods{$r{issue}}},\%r if $use{$r{issue}};
}
close $in or die $?;
for my $r (rows("$root/targets.tsv.gz")) {
    $labels{$r->{issue}}{$r->{method}} = 1 if $use{$r->{issue}};
}

sub manifest {
    my ($k) = @_;
    my $c = $trees->{$k};
    die $k unless $c->{parent} eq $pairs->{$k}{parent};
    open my $h,'-|',@git,'ls-tree','-rz','--full-tree',$c->{parent} or die $!;
    my %tree;
    local $/ = "\0";
    while (<$h>) {
        chomp;
        next unless /\.java$/;
        die $k unless /^100(?:644|755) blob ([a-f0-9]{40})\t(.+)$/s;
        $tree{$2} = $1;
    }
    close $h or die $?;
    my $hash = Digest::SHA->new(256);
    $hash->add("$tree{$_}  $_\n") for sort keys %tree;
    die $k unless keys %tree == $c->{regular_java} && $hash->hexdigest eq $c->{java_manifest_sha256};
    return \%tree;
}

sub rank {
    my ($m,$gold,$promote) = @_;
    my (%count,@scores,@hits);
    ++$count{$_->{method}} for @$m;
    for my $r (@$m) {
        my $s = [$promote->{$r->{id}}//0,$r->{prior_score} || 0];
        push @scores,$s;
        push @hits,$s if $gold->{$r->{method}} && $count{$r->{method}}==1;
    }
    my $tier = max(map {$_->[0]} @hits);
    my $best = max(map {$_->[1]} grep {$_->[0]==$tier} @hits);
    return scalar grep {$_->[0]>$tier || ($_->[0]==$tier && $_->[1]>=$best)} @scores;
}

my %cache;
my $pid = open2(my $from,my $to,@git,'cat-file','--batch');
print "issue,paths,pool,logs,templates,events,matched_sites,ambiguous,new_owners,edited_owners,prior,priority,swaps,swap_promotions,swap_edited,site,owner\n";
for my $k (sort keys %use) {
    my $tree = manifest($k);
    my $m = $methods{$k};
    my $gold = $labels{$k};
    die $k unless $logs{$k} && @$m==$ref->{$k}{pool} && keys %$gold==$ref->{$k}{gold};
    my (%byfile,%sites);
    for my $r (@$m) {
        next unless $r->{method} =~ /^(.+\.java):(\d+)-(\d+) /;
        push @{$byfile{$1}},[$2,$3,$r];
    }
    for my $file (sort keys %$tree) {
        my $id = $tree->{$file};
        if (!exists $cache{$id}) {
            print {$to} "$id\n";
            my $line = <$from>;
            die $id unless $line =~ /^\Q$id\E blob (\d+)$/;
            my $size = $1;
            read($from,my $data,$size)==$size && <$from> eq "\n" or die $id;
            die $id unless sha1_hex("blob $size\0".$data) eq $id;
            $cache{$id} = templates($data);
        }
        for my $tpl (@{$cache{$id}}) {
            my ($line,$level,$start,$end) = @$tpl;
            my @owner = grep { $_->[0]<=$line && $line<=$_->[1] } @{$byfile{$file}//[]};
            $sites{"$file:$line"} = [$level,$start,$end,@owner==1 ? $owner[0][2] : undef];
        }
    }
    my ($found,$events,$matched,$ambiguous) = owners(\%sites,$logs{$k});
    my %promote = map {$_=>1} keys %$found;
    my $edited = grep { $gold->{$_->{method}} } values %$found;
    my ($swaps,$active,$overlap) = (0,0,0);
    for my $other (sort keys %use) {
        next if $other eq $k;
        my ($alt) = owners(\%sites,$logs{$other});
        ++$swaps;
        ++$active if keys %$alt;
        ++$overlap if grep { $gold->{$_->{method}} } values %$alt;
    }
    my $prior = rank($m,$gold,{});
    die "baseline $k" unless $prior==$ref->{$k}{initialized};
    my $site = $matched && keys(%sites)==1 ? (keys %sites)[0] : '';
    my $owner = keys(%$found)==1 ? (values %$found)[0]{method} : '';
    die $k if "$site$owner" =~ /[,\r\n]/;
    print join(',',$k,scalar(keys %$tree),scalar(@$m),scalar(@{$logs{$k}}),scalar(keys %sites),
        $events,$matched,$ambiguous,scalar(keys %$found),$edited,$prior,rank($m,$gold,\%promote),
        $swaps,$active,$overlap,$site,$owner),"\n";
}
close $to or die $!;
close $from or die $!;
waitpid($pid,0)==$pid && !$? or die "blob reader";
