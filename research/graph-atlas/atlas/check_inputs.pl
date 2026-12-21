use strict;
use warnings;
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(digest log_lines production);
use Cohort ();
use LegacyArchive qw(archive_index assert_new historical_replay);
use Digest::SHA qw(sha256_hex);
use Encode qw(encode_utf8);
use JSON::PP;
use Time::HiRes qw(sleep);
use IPC::Open2;
use Fcntl qw(O_WRONLY O_CREAT O_EXCL O_TRUNC);
use Getopt::Long qw(GetOptions);
my ($record,$reuse,$extend,$historical);
GetOptions('record=s'=>\$record,'reuse=s'=>\$reuse,'extend=s'=>\$extend,'historical'=>\$historical) or die 'ledger arguments';
die 'choose a single ledger mode' if defined($record) && (defined($reuse) || defined($extend));

my ($root, $peer, $book, $group) = @ARGV;
$group //= 'ninth';
my @waves = qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth);
my %count = (ninth => 215, tenth => 180, eleventh => 313, twelfth => 178, thirteenth => 91, fourteenth => 466, fifteenth => 91, sixteenth => 27, seventeenth => 81);
$count{eighteenth}=Cohort::size($group,'eighteenth.json','results') if $group eq 'eighteenth';
die "unknown intake" unless exists $count{$group};
pop @waves until $waves[-1] eq $group;
die "expected root and peer catalogue and casebook projections\n" unless defined $book;
my $archive = archive_index();
if ($historical) {
    historical_replay($group,"results/$group-pairs.csv");
    warn "Historical replay of $group includes archived projects. Do not count as independent.\n";
}
my (%repo, %sha, %rev, %proj, %known, %fix, %by_prefix, %hash, %data, %groups, %read, %new, %old, @order);
sub table {
    my ($path, $fn) = @_;
    open my $in, '<', $path or die "$path $!";
    die $path unless <$in> =~ /^issue,/;
    while (<$in>) { chomp; $fn->(split /,/, $_, -1) }
    close $in or die $!;
}
sub previous {
    my ($k,$p,$a,$b,$d) = @_;
    $known{$k} = $proj{$p} = $rev{$a} = $rev{$b} = 1;
    $sha{$d} = 1 if $d;
}
table($peer, sub {previous(@_[0,1,3,4,5])});
die "incomplete catalogue" unless keys %known == 9066;
my %book;
table($book, sub {die $_[0] unless $known{$_[0]} && $proj{$_[1]} && !$book{$_[0]}++});
die "incomplete casebook" unless keys %book == 3356;
table('results/eighth-overlap.csv', sub {
    my ($k,$p,@row) = @_;
    $old{$k} = join(',',@row);
    push @order, $k;
});
my %additional;
my $prior_count = 3285;
my %sequence;
for my $past (@waves) {
    last if $past eq $group;
    $prior_count += $count{$past};
    $sequence{$past} = scalar(keys %sequence) + 1;
    table("results/$past-overlap.csv", sub {
        my ($k,$p,@row) = @_;
        die $k if exists $old{$k} || @row != 7;
        $old{$k} = join(',',@row);
        $additional{$k} = $past;
        push @order,$k;
    });
}
for my $wave (qw(kafka flink zookeeper external reserve next fourth fifth sixth seventh eighth), @waves) {
    my $core = $wave =~ /^(kafka|flink|zookeeper)$/;
    my $file = $core ? $wave : "$wave-pairs";
    my $directory = $core ? '.' : $wave eq 'external' ? 'fresh' : $wave;
    table("results/$file.csv", sub {
        my ($k,$p,$a,$b,$d) = $core ? ($_[0],$wave,$_[1],$_[2],undef) : @_[0,1,6,7,2];
        die $k if exists $repo{$k} or exists $fix{$p}{$b};
        if ($wave eq $group) {
            assert_new($archive,$k,$p,$a,$b) unless $historical;
            die "prior overlap $k" if $known{$k} || $proj{$p} || $sha{$d} || $rev{$a} || $rev{$b};
            $new{$k} = 1;
            push @order, $k;
        } else {
            die $k unless exists $old{$k};
            previous($k,$p,$a,$b,$d);
        }
        $repo{$k} = $p;
        $fix{$p}{$b} = $k;
        $hash{$k} = $d;
        my ($prefix) = split /-/, $k;
        $by_prefix{$directory}{$core ? 'core' : $prefix}{$k} = 1 if !defined($reuse) || $new{$k};
    });
}
die "different cohort" unless keys %repo == @order && keys %old == $prior_count && keys %new == $count{$group};
sub add {
    my ($key,$kind,$token) = @_;
    return unless length $token;
    my $id = sha256_hex(encode_utf8($token));
    $data{$key}{$kind}{$id} = 1;
    $groups{$kind}{$id}{$key} = 1;
}
if (defined $reuse) {
    table($reuse,sub {
        my ($k,$p,$d,$raw,$words,$source)=@_;
        die 'ledger key' unless @_==6 && exists $old{$k} && !$read{$k}++ && $repo{$k} eq $p && ($hash{$k}//'') eq $d;
        die "ledger evidence $k" unless length($raw) && length($source);
        for my $item (['raw',$raw],['words',$words],['source',$source]) {
            my ($kind,$values)=@$item;
            die "ledger multiplicity $k" if $kind ne 'source' && $values=~/ /;
            for my $id (split / /,$values) {
                die "ledger digest $k" unless $id=~/^[0-9a-f]{64}$/ && !$data{$k}{$kind}{$id}++;
                $groups{$kind}{$id}{$k}=1;
            }
        }
    });
    die 'incomplete ledger' unless keys(%read)==keys(%old);
}
for my $dir (sort keys %by_prefix) {
    for my $prefix (sort keys %{$by_prefix{$dir}}) {
        my $wanted = $by_prefix{$dir}{$prefix};
        my @pages = $dir eq '.' ? glob("$root/jira-all-*.json") : glob("$root/$dir/jira/$prefix/*.json");
        die "$dir $prefix" unless @pages;
        my $keys = encode_json($wanted);
        for my $file (@pages) {
            open my $in, '-|', 'jq','-c','--argjson','ids',$keys,
                '.issues[] | select($ids[.key]) | [.key,.fields]', $file or die $!;
            while (<$in>) {
                my ($key,$fields) = @{decode_json($_)};
                die "duplicate $key" if $read{$key}++;
                die "fields $key" if $hash{$key} && digest($fields) ne $hash{$key};
                my $text = join("\n", log_lines($fields->{description}));
                die "no log $key" unless length $text;
                add($key,'raw',$text);
                add($key,'words',join(' ', lc($text) =~ /[a-z]{3,}/g));
            }
            close $in or die $file;
            sleep 0.1;
        }
    }
}
$ENV{GIT_NO_LAZY_FETCH} = 1;
$ENV{GIT_NO_REPLACE_OBJECTS} = 1;
for my $p (sort keys %fix) {
    my @ids = sort grep { !defined($reuse) || $new{$fix{$p}{$_}} } keys %{$fix{$p}};
    next unless @ids;
    my $id = $fix{$p}{$ids[0]};
    my $mirror = $new{$id} ? "$root/$group/$p.git" : $additional{$id} ? "$root/$additional{$id}/$p.git" : "$root/$p.git";
    while (@ids) {
        my @part = splice @ids, 0, 60;
        my $pid = open2(my $from, my $to, 'git','-C',$mirror,'-c','core.quotepath=false','diff-tree','--stdin',
            '--no-renames','--diff-filter=M','--format=!%H','--no-abbrev','--raw','-r');
        print $to "$_\n" for @part;
        close $to or die $!;
        my $k;
        while (<$from>) {
            chomp;
            if (/^!([a-f0-9]{40})$/) { $k = $fix{$p}{$1} // die $_; next }
            next unless length;
            die "$p diff" unless /^:\d+ \d+ ([a-f0-9]{40}) [a-f0-9]{40} M\t(.*)$/;
            my ($h,$path) = ($1,$2);
            add($k, 'source', $h) if production($path, $new{$k} ? $group : $additional{$k});
        }
        close $from or die $!;
        waitpid $pid, 0;
        die $p if $?;
        sleep 0.08;
    }
}
sub peers {
    my ($k, $kind, $historic, $within) = @_;
    my %matches;
    for my $id (keys %{$data{$k}{$kind}}) {
        for my $other (keys %{$groups{$kind}{$id}}) {
            next if $k eq $other || ($historic && $new{$other});
            next if $historic && $additional{$other} &&
                (!$additional{$k} || $sequence{$additional{$k}} < $sequence{$additional{$other}});
            next unless ($repo{$k} eq $repo{$other}) == !!$within;
            $matches{$other} = 1;
        }
    }
    return join(' ',sort keys %matches);
}
print "issue,repo,blobs,raw,words,source,within_raw,within_words,within_source\n";
for my $k (@order) {
    my $n = keys %{$data{$k}{source}};
    die "missing evidence $k" unless $read{$k} && $n;
    my $row = join(',', $n, map { peers($k, $_, !$new{$k}) } qw(raw words source));
    $row = join(',', $row, map { peers($k,$_,1,1) } qw(raw words source)) if $additional{$k};
    if ($new{$k}) { print join(',', $k, $repo{$k}, $row, map { peers($k,$_,0,1) } qw(raw words source)), "\n" }
    else { die "old overlap drift $k $row vs $old{$k}" if $row ne $old{$k} }
}
if (defined $record || defined $extend) {
    my $target=$record//$extend;
    sysopen my $log,$target,O_WRONLY|O_CREAT|(defined($extend) ? O_EXCL : O_TRUNC) or die "$target $!";
    binmode $log;
    print $log "issue,repo,fields_sha256,raw_sha256,words_sha256,source_sha256\n";
    for my $k (sort (keys %old, defined($extend) ? keys %new : ())) {
        print $log join(',',$k,$repo{$k},$hash{$k}//'',map {join(' ',sort keys %{$data{$k}{$_}})} qw(raw words source)),"\n";
    }
    close $log or die $!;
}
