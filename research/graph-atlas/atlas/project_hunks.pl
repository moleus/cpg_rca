use strict;
use warnings;
use Digest::SHA;
use JSON::PP qw(decode_json);
use Time::HiRes qw(usleep);

my ($root,@sets)=@ARGV;
die "expected cache and releases" unless @sets && !grep { !/^(?:new|past)$/ } @sets;
my (%cases,%pin,%target,%routes,%counts,%streams);
my @modes=qw(values receiver wide log exact);
my $pace=$ENV{ATLAS_PACE_MS}//0;
die "invalid pace" unless $pace=~/^\d+$/;
$ENV{GIT_NO_REPLACE_OBJECTS}=1;
$ENV{GIT_NO_LAZY_FETCH}=1;
sub table {
    my ($path,$fn)=@_;
    open my $h,'<',$path or die "$path $!";
    chomp(my $header=<$h>);
    my @cols=split /,/,$header;
    while (<$h>) {
        chomp;
        my @v=split /,/,$_,-1;
        die "schema $path" if @v!=@cols || /"/;
        my %r;
        @r{@cols}=@v;
        $fn->(\%r);
    }
}
sub archived {
    my ($path,$fn)=@_;
    open my $z,'-|','gzip','-dc',$path or die $!;
    <$z>;
    while (<$z>) {
        chomp;
        $fn->(split /\t/,$_,-1);
    }
    close $z or die $path;
}
table('results/project-census.csv',sub {
    my $r=shift;
    $cases{$r->{issue}}=$r;
});
for my $wave (qw(reserve next fourth fifth sixth seventh eighth)) {
    table("results/$wave-pairs.csv",sub {
        my $r=shift;
        my $k=$r->{issue};
        return unless exists $cases{$k};
        die "revision $k" if exists $pin{$k} || $cases{$k}{parent} ne $r->{parent} ||
            $cases{$k}{repo} ne $r->{repo} || $cases{$k}{dataset} ne $wave;
        $pin{$k}=$r;
    });
}
for my $set (@sets) {
    my $prefix="whole/results/$set";
    table("$prefix-methods/inventory.csv",sub {
        my $r=shift;
        my $k=$r->{issue};
        die "projection $k" if exists $streams{$k} || !$pin{$k};
        $streams{$k}=$r;
    }) if $set eq 'new';
    table("$prefix-ranks.csv",sub {
        my $r=shift;
        return unless $r->{scope} eq 'all';
        my $k=$r->{issue};
        die "$k cohort" unless $pin{$k} && $r->{cohort} eq $set && $r->{repo} eq $pin{$k}{repo} &&
            !exists($counts{$k}) && ($cases{$k}{dataset} eq 'eighth')==($set eq 'new');
        $counts{$k}=$r;
    });
    archived("$prefix-targets.tsv.gz",sub {
        my ($k,$name)=@_;
        die "duplicate $k $name" unless $counts{$k} && !$target{$k}{$name}++;
    });
    archived("$prefix-paths.tsv.gz",sub {
        my ($k,$scope,$name,$eligible,$mode,$d,$raw)=@_;
        return unless $scope eq 'all' && grep { $_ eq $mode } @modes;
        die "$k route" unless $target{$k}{$name} && !exists($routes{$k}{$name}{$mode});
        die "quote" unless $raw =~ s/^"(.*)"$/$1/;
        $raw =~ s/""/"/g;
        my $path=decode_json($raw);
        die "$k route length" unless $d>0 && $d==$#$path && $path->[-1][1] eq 'null';
        $routes{$k}{$name}{$mode}=[$eligible,$path];
    });
    my $n=grep { $_->{cohort} eq $set } values %counts;
    die "missing cases $set" unless $n==($set eq 'new'?28:313);
}
sub git {
    my ($repo,@cmd)=@_;
    open my $g,'-|','git','-C',$repo,@cmd or die $!;
    local $/;
    my $s=<$g>;
    close $g or die "git $repo @cmd";
    return $s;
}
sub hunks {
    my ($repo,$parent,$fix,$path)=@_;
    my $diff=git($repo,'diff','--no-ext-diff','--no-textconv','--no-renames','--unified=0',$parent,$fix,'--',$path);
    my (@removed,@inserted);
    while ($diff=~/^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@/mg) {
        my ($a,$n)=($1,$2//1);
        if ($n) {push @removed,[$a,$a+$n-1]}
        else {push @inserted,0+$a}
    }
    return [\@removed,\@inserted];
}
sub visited {
    my $k=shift;
    my $meta=$streams{$k} or return;
    my $file="whole/results/new-methods/$k.all.tsv.gz";
    open my $h,'<',$file or die "$file $!";
    die "sha $k" unless Digest::SHA->new(256)->addfile($h)->hexdigest eq $meta->{sha256};
    close $h or die $!;
    open my $z,'-|','gzip','-dc',$file or die $!;
    my (%points,$d,$n,$methods);
    while (<$z>) {
        usleep($pace*1000) if $pace && $. % 2000==0;
        if (/^P\t0\t/) {
            ++$n;
            my (undef,undef,$id,$next,undef,$point)=split /\t/;
            die "$k node" unless $point=~/^(\d+)\@(.+\.java):(-?\d+)\/([^\/]+)\// && $1==$id;
            my ($p,$line,$kind)=($2,$3,$4);
            next unless $next && $kind=~/^(read|write|op|literal|local|call)$/;
            $points{$p}{$line}++;
        } elsif (/^R\t/) { ++$methods }
        elsif (/^D\t([a-f0-9]{64})/) { $d=$1 }
    }
    close $z or die $file;
    die "$k projection size" unless $meta->{values}==($n//0) && $meta->{methods}==$methods && $meta->{graph} eq $d;
    return \%points;
}
print join("\t",qw(issue repo hypothesis method mode eligible edges start line_changed touched insertion_neighbor removed_lines insertions local parameter instance static use argument return store_load receiver cross_file any_value_lines any_value_changed any_value_neighbor)),"\n";
for my $k (sort keys %counts) {
    my ($parent,$fix,$repo)=@{$pin{$k}}{qw(parent fix repo)};
    my $mirror="$root/$cases{$k}{dataset}/$repo.git";
    my $scores=$counts{$k};
    die "$k denominator" unless keys(%{$target{$k}})==$scores->{gold};
    die "$k parent" unless git($mirror,'show','-s','--format=%P',$fix) eq "$parent\n";
    my (%diff,%n,%eligible);
    my $points=visited($k);
    for my $name (sort keys %{$target{$k}}) {
        my ($file,$lo,$hi)=$name=~/^(.+\.java):(\d+)-(\d+) /;
        die "$k $name" unless defined $hi;
        my ($old,$added)=@{$diff{$file}//=hunks($mirror,$parent,$fix,$file)};
        my (%changed,%adjacent);
        my $insertions=0;
        for my $pair (@$old) {
            my ($a,$b)=@$pair;
            next if $b<$lo || $a>$hi;
            $changed{$_}=1 for ($a<$lo?$lo:$a)..($b>$hi?$hi:$b);
        }
        for my $a (@$added) {
            next unless $lo<=$a && $a<$hi;
            $insertions++;
            $adjacent{$a}=$adjacent{$a+1}=1;
        }
        die "$k target outside diff $name" unless keys(%changed) || $insertions;
        my @extra=('')x3;
        if ($points) {
            my @visited=grep { $_>=$lo && $_<=$hi } keys %{$points->{$file}};
            @extra=(scalar @visited,scalar(grep { $changed{$_} } @visited),scalar(grep { $adjacent{$_} } @visited));
        }
        for my $mode (@modes) {
            my @walk=$mode eq 'values' ? @extra : ('')x3;
            my @base=($k,$repo,$scores->{hypothesis},$name,$mode);
            my @sizes=(scalar(keys %changed),$insertions);
            my $r=$routes{$k}{$name}{$mode};
            if (!$r) {
                print join("\t",@base,'',0,('')x4,@sizes,('')x10,@walk),"\n";
                next;
            }
            my ($ok,$path)=@$r;
            $n{$mode}++;
            $eligible{$mode}+=$ok;
            my (%op,%rel,%lines,@links,$first,$other);
            for my $point (@$path) {
                my ($p,$edge)=@$point;
                my ($name,$num,$kind)=$p=~/^\d+\@(.+\.java):(-?\d+)\/([^\/]+)\//;
                die "$k format $p" unless $kind;
                $op{$kind}=1;
                $rel{$edge}=1;
                push @links,$edge;
                $other=1 if $name ne $file;
                $first//=$num;
                $lines{$num}=1 if $file eq $name && $lo<=$num && $num<=$hi;
            }
            die "$k origin" unless $path->[0][0]=~/^\d+\@\Q$file\E:/;
            my $touched=grep { $changed{$_} } keys %lines;
            my $neighbor=grep { $adjacent{$_} } keys %lines;
            my $store=join(' ',@links)=~/\bstore load\b/;
            print join("\t",@base,$ok,$#$path,$first,0+!!$changed{$first},0+!!$touched,0+!!$neighbor,@sizes,
                (map { $op{$_}//0 } qw(local parameter instance static)),
                (map { $rel{$_}//0 } qw(use argument return)),0+!!$store,0+!!($rel{receiver} || $rel{unresolvedReceiver}),($other//0),@walk),"\n";
        }
    }
    for my $m (@modes) {
        die "$k missing $m" unless ($n{$m}//0)==$scores->{$m.'_targets'} && ($eligible{$m}//0)==$scores->{$m.'_eligible'};
    }
    usleep(1000*$pace) if $pace;
}
