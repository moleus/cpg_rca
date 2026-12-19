use strict;
use warnings;
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(stamp digest production);
use Time::HiRes qw(sleep);
use JSON::PP;

my ($root,$pace,$group) = @ARGV;
die "unknown group" if defined $group && $group !~ /\A(?:tenth|eleventh)\z/;
die "expected cache location\n" unless defined $root;
$pace //= 0;
die "expected nonnegative pause in milliseconds\n" unless $pace =~ /^\d+$/;
$ENV{GIT_NO_LAZY_FETCH} = 1;
$ENV{GIT_NO_REPLACE_OBJECTS} = 1;
$ENV{GIT_LITERAL_PATHSPECS} = 1;
my (%cases,%want,%jira,%fields,%prior,%roots,@order);
sub read_table {
    my ($path,$fn)=@_;
    open my $h,'<',$path or die "$path $!";
    die "schema $path" unless <$h> =~ /^issue,/;
    while (<$h>) { chomp; $fn->(split /,/,$_,-1) }
    close $h or die $!;
}
for my $name ($group ? ($group) : qw(project ninth)) {
    read_table("results/$name-census.csv",sub {
        my ($k,$repo,$wave,$parent)=@_;
        die $k if exists $cases{$k} || $k !~ /^([A-Z0-9]+)-\d+$/;
        $want{"$wave/jira/$1"}{$k}=1;
        $cases{$k}=[$repo,$wave,$parent];
        push @order,$k;
    });
}
for my $wave ($group ? ($group) : qw(reserve next fourth fifth sixth seventh eighth ninth)) {
    read_table("results/$wave-pairs.csv",sub {
        my ($k,$repo,$sha,undef,undef,undef,$parent,$fix,$count)=@_;
        return unless exists $cases{$k};
        die "pair $k" if exists $fields{$k} || "@{$cases{$k}}" ne "$repo $wave $parent";
        $fields{$k}=[$sha,$fix,$count];
    });
}
read_table("results/drift.csv",sub {
    my ($k,@rest)=@_;
    $prior{$k}=[@rest[3..8]] if exists $cases{$k};
});
open my $g,'-|','gzip','-dc','results/project-roots.tsv.gz' or die $!;
<$g>;
while (<$g>) {
    chomp;
    my ($k,$kind,$rank,$label)=split /\t/;
    next if $group;
    die $k unless exists $cases{$k} && $label =~ /^(.+\.java):\d+-\d+ /;
    $roots{$k}{$kind}{$1}=1;
}
close $g or die $!;
for my $dir (sort keys %want) {
    my $ids=encode_json($want{$dir});
    for my $p (sort glob("$root/$dir/*.json")) {
        open my $f,'-|','jq','-c','--argjson','ids',$ids,'.issues[] | select($ids[.key]) | [.key,.fields]', $p or die $!;
        while (<$f>) {
            my ($k,$r)=@{decode_json($_)};
            die "hash $k" unless !exists $jira{$k} && digest($r) eq $fields{$k}[0];
            $jira{$k}=stamp($r->{created});
        }
        close $f or die $p;
        sleep($pace/1000);
    }
}
my @git;
sub git {
    open my $g,'-|',@git,@_ or die "@_ $!";
    local $/;
    my $s=<$g>;
    close $g or die "@_";
    return $s;
}
sub blobs {
    my ($rev,@paths)=@_;
    my %b;
    return \%b if !$rev || !@paths;
    for (split /\0/,git("ls-tree","-z",$rev,"--",@paths)) {
        die $_ unless /^\d+ \w+ (\w+)\t(.+)$/s;
        $b{$2}=$1;
    }
    return \%b;
}
$|=1;
print "issue,repo,dataset,report_epoch,parent_epoch,author_epoch,fix_epoch,report_ancestor,ancestor_epoch,prior_check,modified,same,changed,absent,unknown,log_files,log_same,log_changed,log_absent,log_unknown,frame_files,frame_same,frame_changed,frame_absent,frame_unknown\n";
for my $k (@order) {
    my ($repo,$wave,$parent)=@{$cases{$k}};
    my (undef,$fix,$expected)=@{$fields{$k}};
    my $created=$jira{$k} // die "missing $k";
    my $clock=int($created);
    @git=('git','-C',"$root/$wave/$repo.git");
    my %info;
    for (split /\n/,git("log","--no-walk=unsorted","--format=%H %at %ct %P",$parent,$fix)) {
        my ($id,@m)=split / /;
        $info{$id}=\@m;
    }
    my ($author,$time,$par,@others)=@{$info{$fix}};
    my $before=$info{$parent}[1];
    die "history $k" unless !@others && $par eq $parent && $time >= $created && $before =~ /^\d+$/;
    my $at=$parent;
    if ($before > $clock) {
        $at=git("rev-list","--first-parent","-1","--before=\@$clock",$parent);
        chomp $at;
    }
    my $epoch='';
    if ($at) {
        $epoch=git("log","-1","--format=%ct",$at);
        chomp $epoch;
        die "future $k" unless $epoch =~ /^\d+$/ && $epoch <= $clock;
    }
    die "legacy mismatch $k" if $prior{$k} && "@{$prior{$k}}" ne "$clock $before $time $at $parent $fix";
    my %modified=map { $_ => 1 } grep { production($_) } split /\0/,
        git("diff-tree","--no-commit-id","--no-renames","--diff-filter=M","-r","-z","--name-only",$parent,$fix);
    die "modified $k" unless keys(%modified)==$expected;
    my @sets=(\%modified);
    push @sets,map { $roots{$k}{$_} // {} } qw(log frame) unless $wave eq 'ninth' || $group;
    my %paths=map { $_ => 1 } map { keys %$_ } @sets;
    my $now=blobs($parent,sort keys %paths);
    die "missing file $k" unless keys(%$now)==keys(%paths);
    my $then=$parent eq $at ? $now : blobs($at,sort keys %paths);
    my @out=($k,$repo,$wave,$clock,$before,$author,$time,$at,$epoch,0+exists($prior{$k}));
    for my $set (@sets) {
        my @n=(0,0,0,0);
        for my $path (keys %$set) {
            my $i=!$at ? 3 : !exists $then->{$path} ? 2 : $then->{$path} ne $now->{$path} ? 1 : 0;
            ++$n[$i];
        }
        push @out,scalar(keys %$set),@n;
    }
    push @out, ('') x 10 if $wave eq 'ninth' || $group;
    print join(',',@out),"\n";
    sleep($pace/1000);
}
